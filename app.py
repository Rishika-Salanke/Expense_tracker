from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_pymongo import PyMongo
from bson import ObjectId
from datetime import datetime, timedelta
from functools import wraps
import bcrypt
import json
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

mongo = PyMongo(app)


users_collection = mongo.db.users
expenses_collection = mongo.db.expenses
budgets_collection = mongo.db.budgets
groups_collection = mongo.db.groups


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def get_current_month():
    return datetime.now().strftime("%Y-%m")

def calculate_category_spending(user_id, category, month=None):
    """Calculate total spending for a category in a month"""
    if not month:
        month = get_current_month()
    
    start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)
    
    query = {
        'user_id': ObjectId(user_id),
        'category': category,
        'date': {'$gte': start_date, '$lt': end_date}
    }
    
    pipeline = [
        {'$match': query},
        {'$group': {'_id': None, 'total': {'$sum': '$amount'}}}
    ]
    
    result = list(expenses_collection.aggregate(pipeline))
    return result[0]['total'] if result else 0

def check_budget_alerts(user_id, category, amount):
    """Check and send budget alerts (in-app notifications only)"""
    month = get_current_month()
    budget = budgets_collection.find_one({
        'user_id': ObjectId(user_id),
        'category': category,
        'month': month
    })
    
    if not budget:
        return
    
    total_spent = calculate_category_spending(user_id, category, month)
    

    if total_spent > budget['amount']:
        flash(f'⚠️ Budget exceeded for {category}! Spent: ${total_spent:.2f} of ${budget["amount"]:.2f}', 'warning')
    
    
    elif not budget.get('alert_sent', False):
        remaining = budget['amount'] - total_spent
        percentage_left = (remaining / budget['amount']) * 100
        
        if percentage_left <= budget.get('alert_threshold', 10):
            flash(f'⚠️ Only {percentage_left:.1f}% of your {category} budget left! Remaining: ${remaining:.2f}', 'info')
            budgets_collection.update_one(
                {'_id': budget['_id']},
                {'$set': {'alert_sent': True}}
            )


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = users_collection.find_one({'username': username})
        
        if user and bcrypt.checkpw(password.encode('utf-8'), user['password']):
            session['user_id'] = str(user['_id'])
            session['username'] = user['username']
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return render_template('login_register.html', action='login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email', '')  # Email is now optional
        password = request.form.get('password')
        
      
        if users_collection.find_one({'username': username}):
            flash('Username already exists', 'error')
            return redirect(url_for('register'))
        
      
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
     
        user_data = {
            'username': username,
            'email': email if email else None,
            'password': hashed_password,
            'created_at': datetime.now()
        }
        
        users_collection.insert_one(user_data)
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('login_register.html', action='register')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_id = ObjectId(session['user_id'])
    month = request.args.get('month', get_current_month())
    
   
    recent_expenses = list(expenses_collection.find(
        {'user_id': user_id}
    ).sort('date', -1).limit(10))
    

    start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)
    
    total_query = {
        'user_id': user_id,
        'date': {'$gte': start_date, '$lt': end_date}
    }
    
    pipeline = [
        {'$match': total_query},
        {'$group': {'_id': None, 'total': {'$sum': '$amount'}}}
    ]
    
    result = list(expenses_collection.aggregate(pipeline))
    total_spent = result[0]['total'] if result else 0
    
    
    category_pipeline = [
        {'$match': total_query},
        {'$group': {'_id': '$category', 'total': {'$sum': '$amount'}}},
        {'$sort': {'total': -1}}
    ]
    
    category_totals = list(expenses_collection.aggregate(category_pipeline))
    
    
    budgets = list(budgets_collection.find({
        'user_id': user_id,
        'month': month
    }))
    
    return render_template('dashboard.html',
                         recent_expenses=recent_expenses,
                         total_spent=total_spent,
                         category_totals=category_totals,
                         budgets=budgets,
                         current_month=month,
                         calculate_category_spending=calculate_category_spending,
                         now=datetime.now())

@app.route('/add_expense', methods=['GET', 'POST'])
@login_required
def add_expense():
    if request.method == 'POST':
        amount = float(request.form.get('amount'))
        category = request.form.get('category')
        description = request.form.get('description')
        date = request.form.get('date') or datetime.now()
        group_id = request.form.get('group_id')
        
        expense_data = {
            'user_id': ObjectId(session['user_id']),
            'amount': amount,
            'category': category,
            'description': description,
            'date': datetime.strptime(date, '%Y-%m-%d') if isinstance(date, str) else date,
            'created_at': datetime.now()
        }
        
        if group_id and group_id != 'none':
            expense_data['group_id'] = ObjectId(group_id)
        
        expenses_collection.insert_one(expense_data)
        
       
        check_budget_alerts(session['user_id'], category, amount)
        
        flash('Expense added successfully!', 'success')
        return redirect(url_for('dashboard'))
  
    groups = list(groups_collection.find({
        'members': ObjectId(session['user_id'])
    }))
    
    return render_template('add_expense.html', groups=groups, now=datetime.now())

@app.route('/set_budget', methods=['GET', 'POST'])
@login_required
def set_budget():
    if request.method == 'POST':
        category = request.form.get('category')
        amount = float(request.form.get('amount'))
        month = request.form.get('month')
        alert_threshold = float(request.form.get('alert_threshold', 10))
        
        budget_data = {
            'user_id': ObjectId(session['user_id']),
            'category': category,
            'amount': amount,
            'month': month,
            'alert_threshold': alert_threshold,
            'alert_sent': False,
            'created_at': datetime.now()
        }
        
    
        budgets_collection.update_one(
            {
                'user_id': ObjectId(session['user_id']),
                'category': category,
                'month': month
            },
            {'$set': budget_data},
            upsert=True
        )
        
        flash('Budget set successfully!', 'success')
        return redirect(url_for('dashboard'))
    
   
    user_budgets = list(budgets_collection.find({
        'user_id': ObjectId(session['user_id'])
    }).sort('month', -1))
    
    return render_template('set_budget.html', 
                         budgets_collection=budgets_collection,
                         calculate_category_spending=calculate_category_spending,
                         session=session,
                         user_budgets=user_budgets,
                         now=datetime.now())

@app.route('/reports')
@login_required
def reports():
    user_id = ObjectId(session['user_id'])
    month = request.args.get('month', get_current_month())
    
   
    start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)
    
    query = {
        'user_id': user_id,
        'date': {'$gte': start_date, '$lt': end_date}
    }
    
    pipeline = [
        {'$match': query},
        {'$group': {'_id': '$category', 'total': {'$sum': '$amount'}}},
        {'$sort': {'total': -1}}
    ]
    
    category_totals = list(expenses_collection.aggregate(pipeline))
    
 
    budgets = {}
    budget_docs = budgets_collection.find({'user_id': user_id, 'month': month})
    for budget in budget_docs:
        budgets[budget['category']] = budget['amount']
    
    
    total_query = {
        'user_id': user_id,
        'date': {'$gte': start_date, '$lt': end_date}
    }
    
    total_pipeline = [
        {'$match': total_query},
        {'$group': {'_id': None, 'total': {'$sum': '$amount'}}}
    ]
    
    result = list(expenses_collection.aggregate(total_pipeline))
    total_spent = result[0]['total'] if result else 0
    
    return render_template('reports.html',
                         category_totals=category_totals,
                         budgets=budgets,
                         total_spent=total_spent,
                         current_month=month)

@app.route('/groups')
@login_required
def groups():
    user_id = ObjectId(session['user_id'])
    
   
    user_groups = list(groups_collection.find({
        'members': user_id
    }))
    
    return render_template('groups.html', groups=user_groups)

@app.route('/create_group', methods=['POST'])
@login_required
def create_group():
    group_name = request.form.get('group_name')
    member_usernames = request.form.get('members', '').split(',')
    
    
    member_ids = [ObjectId(session['user_id'])]
    for username in member_usernames:
        username = username.strip()
        if username:
            user = users_collection.find_one({'username': username})
            if user:
                member_ids.append(user['_id'])
    
    group_data = {
        'name': group_name,
        'members': member_ids,
        'created_by': ObjectId(session['user_id']),
        'created_at': datetime.now(),
        'expenses': []
    }
    
    groups_collection.insert_one(group_data)
    flash('Group created successfully!', 'success')
    return redirect(url_for('groups'))

@app.route('/group/<group_id>')
@login_required
def group_detail(group_id):
    group = groups_collection.find_one({'_id': ObjectId(group_id)})
    
    if not group:
        flash('Group not found', 'error')
        return redirect(url_for('groups'))
    
  
    group_expenses = list(expenses_collection.find({
        'group_id': ObjectId(group_id)
    }).sort('date', -1))
    
    
    balances = calculate_group_balances(group_expenses, group['members'])
   
    members = []
    for member_id in group['members']:
        user = users_collection.find_one({'_id': member_id})
        if user:
            members.append({
                'id': str(user['_id']),
                'username': user['username']
            })
    
    return render_template('group_detail.html',
                         group=group,
                         expenses=group_expenses,
                         balances=balances,
                         members=members)

def calculate_group_balances(expenses, members):
    """Calculate balances for group members"""
    balances = {str(member_id): 0 for member_id in members}
    
    for expense in expenses:
        payer_id = str(expense['user_id'])
        amount = expense['amount']
        split_count = len(members)
        split_amount = amount / split_count
        
      
        balances[payer_id] += amount - split_amount
        
       
        for member_id in members:
            if str(member_id) != payer_id:
                balances[str(member_id)] -= split_amount
    
    return balances

@app.route('/api/expenses')
@login_required
def api_expenses():
    user_id = ObjectId(session['user_id'])
    month = request.args.get('month', get_current_month())
    
    start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)
    
    expenses = list(expenses_collection.find({
        'user_id': user_id,
        'date': {'$gte': start_date, '$lt': end_date}
    }).sort('date', -1))
    
    
    for expense in expenses:
        expense['_id'] = str(expense['_id'])
        expense['user_id'] = str(expense['user_id'])
        expense['date'] = expense['date'].isoformat()
    
    return jsonify(expenses)

@app.route('/api/category_totals')
@login_required
def api_category_totals():
    user_id = ObjectId(session['user_id'])
    month = request.args.get('month', get_current_month())
    
    start_date = datetime.strptime(month + "-01", "%Y-%m-%d")
    if start_date.month == 12:
        end_date = datetime(start_date.year + 1, 1, 1)
    else:
        end_date = datetime(start_date.year, start_date.month + 1, 1)
    
    pipeline = [
        {'$match': {
            'user_id': user_id,
            'date': {'$gte': start_date, '$lt': end_date}
        }},
        {'$group': {'_id': '$category', 'total': {'$sum': '$amount'}}},
        {'$sort': {'total': -1}}
    ]
    
    results = list(expenses_collection.aggregate(pipeline))
    
    return jsonify(results)

if __name__ == '__main__':
    app.run(debug=True, port=5000)