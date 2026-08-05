import bottle
from bottle import request, response, static_file, route, run
import os
import sys

# Ensure the backend directory is in the python path so imports work correctly when run via Gunicorn
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data_service import data_service

app = bottle.Bottle()

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend')

# CORS hook
@app.hook('after_request')
def enable_cors():
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'PUT, GET, POST, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Origin, Accept, Content-Type, X-Requested-With, X-CSRF-Token'

@app.route('/api/upload', method='POST')
def upload_csv():
    upload = request.files.get('file')
    if not upload:
        response.status = 400
        return {"message": "No file uploaded"}
        
    file_location = f"uploaded_{upload.filename}"
    upload.save(file_location, overwrite=True)
    
    success = data_service.load_data(file_location)
    if success:
        return {"message": "Data uploaded and processed successfully"}
    
    response.status = 400
    error_msg = getattr(data_service, 'last_error', "Unknown error")
    return {"message": f"Failed to process data: {error_msg}"}

def extract_filters():
    return dict(request.query)

@app.route('/api/filters')
def get_filters():
    return data_service.get_filters()

@app.route('/api/executive-summary')
def get_executive_summary():
    filters = extract_filters()
    return data_service.get_executive_summary(filters)

@app.route('/api/sales-trend')
def get_sales_trend():
    filters = extract_filters()
    return data_service.get_sales_trend(filters)

@app.route('/api/cohort')
def get_cohort():
    filters = extract_filters()
    return data_service.get_cohort_analysis(filters)

@app.route('/api/customer')
def get_customer():
    filters = extract_filters()
    return data_service.get_customer_analysis(filters)

@app.route('/api/performance/<group>')
def get_performance(group):
    filters = extract_filters()
    mapping = {
        'store': 'Branch',
        'rbm': 'RBM',
        'bdm': 'BDM',
        'staff': 'Staff',
        'product': 'Product',
        'category': 'Category',
        'item_category': 'Item Category',
        'brand': 'Brand',
        'state': 'State',
        'pincode': 'Pincode'
    }
    col = mapping.get(group.lower())
    if not col:
        response.status = 400
        return {"error": "Invalid group"}
    
    return {"data": data_service.get_group_performance(filters, col)}

@app.route('/api/pareto/<group>')
def get_pareto(group):
    filters = extract_filters()
    mapping = {'product': 'Product', 'store': 'Branch', 'brand': 'Brand'}
    col = mapping.get(group.lower())
    if not col: 
        response.status = 400
        return {"error": "Invalid group"}
    
    data = data_service.apply_filters(filters)
    if not data: return {"data": []}
    
    from collections import defaultdict
    entity_sales = defaultdict(float)
    for row in data:
        entity_sales[row[col]] += row['Sold Price']
        
    sorted_entities = sorted(entity_sales.items(), key=lambda x: x[1], reverse=True)
    total_sales = sum(v for k, v in sorted_entities)
    
    cumulative_sales = 0
    top_20_percent = []
    
    for k, v in sorted_entities:
        cumulative_sales += v
        cum_pct = (cumulative_sales / total_sales) * 100
        top_20_percent.append({
            col: k,
            'Sold Price': v,
            'Cumulative %': cum_pct
        })
        if cum_pct > 80:
            break
            
    return {
        'total_entities': len(sorted_entities),
        'top_entities_count': len(top_20_percent),
        'data': top_20_percent
    }

# Serve Frontend static files
@app.route('/')
def index():
    return static_file('index.html', root=FRONTEND_DIR)

@app.route('/<filepath:path>')
def serve_static(filepath):
    return static_file(filepath, root=FRONTEND_DIR)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    print(f"Starting Retail Sales Dashboard Backend on http://0.0.0.0:{port} ...")
    run(app, host='0.0.0.0', port=port, server='wsgiref')
