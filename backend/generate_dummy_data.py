import csv
import random
from datetime import datetime, timedelta

def generate_dummy_data(num_records=5000, output_file='sales_data.csv'):
    random.seed(42)

    branches = ['Store A', 'Store B', 'Store C', 'Store D', 'Store E']
    rbms = ['RBM_North', 'RBM_South', 'RBM_East', 'RBM_West']
    bdms = ['BDM_1', 'BDM_2', 'BDM_3', 'BDM_4', 'BDM_5']
    states = ['Delhi', 'Maharashtra', 'Karnataka', 'Tamil Nadu', 'Gujarat']
    staff = ['Staff 1', 'Staff 2', 'Staff 3', 'Staff 4', 'Staff 5']
    categories = ['Electronics', 'Home Appliances', 'Mobiles', 'Accessories']
    brands = ['Samsung', 'Apple', 'LG', 'Sony', 'Whirlpool']
    financiers = ['Bajaj Finance', 'HDFC', 'IDFC', 'Cash']
    
    products = []
    for c in categories:
        for b in brands:
            products.append(f"{b} {c} Model {random.randint(100,999)}")
            
    dates = [datetime(2023, 1, 1) + timedelta(days=x) for x in range(365)]
    
    data = []
    headers = [
        'Slno', 'Branch', 'RBM', 'BDM', 'Date', 'Time', 'Invoice Number', 
        'Customer Name', 'Customer Mobile', 'Pincode', 'State', 'Staff', 
        'Product', 'Category', 'Brand', 'Item Group', 'Item Category', 
        'Item Code', 'Item Name', 'IMEI', 'QTY', 'Financier', 'Finance', 
        'Delivery Order No', 'EMI', 'MOP', 'Sold Price', 'Tax%', 
        'Taxable Value', 'Tax', 'Margin Money', 'Down Payment', 
        'Processing Charge', 'Service Charge', 'DBD Charge', 
        'Indirect Discount', 'Direct Discount', 'BuyBack Amount', 
        'Addition', 'Deduction'
    ]
    
    for i in range(num_records):
        branch = random.choice(branches)
        rbm = random.choice(rbms)
        bdm = random.choice(bdms)
        date = random.choice(dates)
        time = f"{random.randint(9, 21):02d}:{random.randint(0, 59):02d}"
        invoice_number = f"INV-{10000+i}"
        customer_name = f"Customer {i}"
        customer_mobile = f"98{random.randint(10000000, 99999999)}"
        pincode = random.randint(100000, 999999)
        state = random.choice(states)
        staff_name = random.choice(staff)
        
        category = random.choice(categories)
        brand = random.choice(brands)
        product_options = [p for p in products if category in p and brand in p]
        product = random.choice(product_options) if product_options else f"{brand} {category} Item"
        item_group = f"{category} Group"
        item_category = f"{category} Cat"
        item_code = f"ITEM-{random.randint(100, 999)}"
        imei = f"IMEI{random.randint(100000000000000, 999999999999999)}" if category == 'Mobiles' else ''
        
        qty = random.randint(1, 3)
        sold_price = round(random.uniform(1000, 50000), 2) * qty
        
        financier = random.choice(financiers)
        is_finance = financier != 'Cash'
        finance = sold_price * 0.9 if is_finance else 0
        emi = round(finance / 6, 2) if is_finance else 0
        down_payment = sold_price - finance if is_finance else sold_price
        
        tax_pct = 18
        taxable_value = round(sold_price / (1 + (tax_pct/100)), 2)
        tax = round(sold_price - taxable_value, 2)
        margin_money = round(taxable_value * 0.15, 2)
        
        processing_charge = random.choice([0, 500, 1000]) if is_finance else 0
        service_charge = random.choice([0, 200, 500])
        dbd_charge = random.choice([0, 100, 300]) if is_finance else 0
        
        direct_discount = round(random.uniform(0, 1000), 2) if random.random() > 0.5 else 0
        indirect_discount = round(random.uniform(0, 500), 2) if random.random() > 0.7 else 0
        
        buyback_amount = round(random.uniform(500, 5000), 2) if random.random() > 0.8 else 0
        
        row = [
            i + 1, branch, rbm, bdm, date.strftime("%Y-%m-%d"), time, invoice_number,
            customer_name, customer_mobile, pincode, state, staff_name,
            product, category, brand, item_group, item_category, item_code,
            product, imei, qty, financier, finance,
            f"DO-{random.randint(1000, 9999)}" if is_finance else "",
            emi, 'EMI' if is_finance else 'Cash', sold_price, tax_pct,
            taxable_value, tax, margin_money, down_payment,
            processing_charge, service_charge, dbd_charge,
            indirect_discount, direct_discount, buyback_amount,
            0, 0
        ]
        data.append(row)
        
    with open(output_file, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(data)
        
    print(f"Generated {num_records} records to {output_file}")

if __name__ == "__main__":
    generate_dummy_data()
