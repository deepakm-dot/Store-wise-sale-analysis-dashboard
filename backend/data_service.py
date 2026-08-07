import csv
import os
from datetime import datetime
from collections import defaultdict
import io
import pickle

class DataService:
    def __init__(self, file_path='sales_data.csv'):
        self.file_path = file_path
        self.data = []
        self.headers = []
        self.last_error = ""
        self.ensure_data_loaded()

    def ensure_data_loaded(self):
        if not self.data:
            if os.path.exists('shared_data.pkl'):
                try:
                    with open('shared_data.pkl', 'rb') as f:
                        self.data = pickle.load(f)
                except Exception as e:
                    print(f"Failed to load shared_data.pkl: {e}")
            if not self.data and self.file_path and os.path.exists(self.file_path):
                self.load_data()

    def load_data(self, file_path=None):
        if file_path:
            self.file_path = file_path
            
        if not os.path.exists(self.file_path):
            return False
            
        try:
            import pandas as pd
            import numpy as np
            import zipfile
            
            if self.file_path.endswith('.zip'):
                with zipfile.ZipFile(self.file_path, 'r') as z:
                    file_name = z.namelist()[0]
                    with z.open(file_name) as f:
                        if file_name.endswith('.xlsx'):
                            df = pd.read_excel(f, engine='openpyxl')
                        else:
                            df = pd.read_csv(f, encoding='utf-8-sig', on_bad_lines='skip', encoding_errors='replace')
            elif self.file_path.endswith('.xlsx'):
                df = pd.read_excel(self.file_path, engine='openpyxl')
            else:
                df = pd.read_csv(self.file_path, encoding='utf-8-sig', on_bad_lines='skip', encoding_errors='replace')
                
            # Clean headers
            df.columns = df.columns.str.strip()
            self.headers = list(df.columns)
            
            # 1. Parse Dates safely
            if 'Date' in df.columns:
                df['Date'] = pd.to_datetime(df['Date'], errors='coerce', dayfirst=True)
                df.loc[df['Date'].isna(), 'Date'] = pd.Timestamp.now()
            else:
                df['Date'] = pd.Timestamp.now()
                
            # 2. Parse numerics
            num_cols = ['Sold Price', 'Finance', 'Direct Discount', 'Indirect Discount', 'BuyBack Amount']
            for col in num_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)
                    
            if 'QTY' in df.columns:
                df['QTY'] = pd.to_numeric(df['QTY'], errors='coerce').fillna(0).astype(int)
                
            # 3. Clean strings
            str_cols = ['RBM', 'BDM', 'Branch', 'State', 'Category', 'Item Category', 'Brand', 'Staff', 'Financier', 'MOP', 'Invoice Number', 'Customer Mobile', 'Pincode']
            for col in str_cols:
                if col in df.columns:
                    df[col] = df[col].astype(str).str.strip().replace({'nan': '', 'None': ''})
                    df[col] = df[col].replace([np.nan], '')
                else:
                    df[col] = ''
                    
            # 4. Standardize 'Item Category'
            if 'Item Category' in df.columns:
                df['Item Category'] = df['Item Category'].str.upper()
                df.loc[df['Item Category'].str.startswith('REFRIGERATOR', na=False), 'Item Category'] = 'REFRIGERATOR'
                df.loc[df['Item Category'].str.startswith('WASHING MACHINE', na=False), 'Item Category'] = 'WASHING MACHINE'
                df.loc[df['Item Category'].str.startswith('TV 18', na=False), 'Item Category'] = 'TV'
                df.loc[df['Item Category'].str.startswith('AC INDOOR', na=False), 'Item Category'] = 'AIR CONDITIONER'
                
            # Convert to list of dicts for backward compatibility with the rest of the application
            records = df.to_dict('records')
            for row in records:
                if isinstance(row.get('Date'), pd.Timestamp):
                    row['Date'] = row['Date'].to_pydatetime()
                    
            self.data = records
            try:
                with open('shared_data.pkl', 'wb') as f:
                    pickle.dump(records, f)
            except Exception as e:
                print(f"Failed to save shared_data.pkl: {e}")
                
            return True
            
        except Exception as e:
            import traceback
            self.last_error = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
            print(f"Error reading file with Pandas: {self.last_error}")
            return False

    def get_filters(self):
        self.ensure_data_loaded()
        if not self.data: 
            return {
                'rbm': [], 'bdm': [], 'branch': [], 'state': [], 'category': [], 
                'item_category': [], 'brand': [], 'staff': [], 'financier': [],
                'min_date': '', 'max_date': ''
            }
        filters = defaultdict(set)
        min_date = self.data[0]['Date']
        max_date = self.data[0]['Date']
        
        for row in self.data:
            filters['rbm'].add(row.get('RBM'))
            filters['bdm'].add(row.get('BDM'))
            filters['branch'].add(row.get('Branch'))
            filters['state'].add(row.get('State'))
            filters['category'].add(row.get('Category'))
            filters['item_category'].add(row.get('Item Category'))
            filters['brand'].add(row.get('Brand'))
            filters['staff'].add(row.get('Staff'))
            filters['financier'].add(row.get('Financier'))
            if row['Date'] < min_date: min_date = row['Date']
            if row['Date'] > max_date: max_date = row['Date']
            
        result = {
            k: sorted(list(v - {None, ''})) for k, v in filters.items()
        }
        result['min_date'] = min_date.strftime('%Y-%m-%d')
        result['max_date'] = max_date.strftime('%Y-%m-%d')
        return result

    def apply_filters(self, filters):
        self.ensure_data_loaded()
        if not self.data: return []
        
        filtered_data = []
        
        # Parse filter inputs
        f_start = datetime.strptime(filters.get('start_date'), "%Y-%m-%d") if filters.get('start_date') else None
        if filters.get('end_date'):
            f_end = datetime.strptime(filters.get('end_date'), "%Y-%m-%d")
            # Set time to end of day to include all transactions on that day
            f_end = f_end.replace(hour=23, minute=59, second=59)
        else:
            f_end = None
            
        f_sets = {}
        for key in ['rbm', 'bdm', 'branch', 'state', 'category', 'item_category', 'brand', 'staff', 'financier']:
            if filters.get(key):
                f_sets[key] = set(filters[key].split(','))
                
        # Mapping from filter key to row key
        key_map = {
            'rbm': 'RBM', 'bdm': 'BDM', 'branch': 'Branch', 'state': 'State',
            'category': 'Category', 'item_category': 'Item Category',
            'brand': 'Brand', 'staff': 'Staff', 'financier': 'Financier'
        }

        for row in self.data:
            valid = True
            if f_start and row['Date'] < f_start: valid = False
            if f_end and row['Date'] > f_end: valid = False
            
            if valid:
                for k, v_set in f_sets.items():
                    if row.get(key_map[k]) not in v_set:
                        valid = False
                        break
            
            if valid:
                filtered_data.append(row)
                
        return filtered_data

    # SECTION 1 – EXECUTIVE SUMMARY
    def get_executive_summary(self, filters):
        data = self.apply_filters(filters)
        if not data: return {}

        total_sales = sum(row['Sold Price'] for row in data)
        total_qty = sum(row['QTY'] for row in data)
        invoices = set(row['Invoice Number'] for row in data)
        total_invoices = len(invoices)
        customers = set(row['Customer Mobile'] for row in data if row.get('Customer Mobile'))
        customer_count = len(customers) if len(customers) > 0 else total_invoices
        
        finance_sales = sum(row['Sold Price'] for row in data if row['MOP'] == 'EMI')
        cash_sales = total_sales - finance_sales
        total_discount = sum(row['Direct Discount'] + row['Indirect Discount'] for row in data)
        total_buyback = sum(row['BuyBack Amount'] for row in data)
        
        return {
            'Total Sales Value': total_sales,
            'Total Quantity Sold': total_qty,
            'Total Invoices': total_invoices,
            'Average Bill Value': total_sales / total_invoices if total_invoices else 0,
            'Average Selling Price': total_sales / customer_count if customer_count else 0,
            'Finance Sales Value': finance_sales,
            'Cash Sales Value': cash_sales,
            'Finance Penetration %': (finance_sales / total_sales * 100) if total_sales else 0,
            'Total Discount Given': total_discount,
            'Total BuyBack Value': total_buyback
        }

    def get_sales_trend(self, filters):
        data = self.apply_filters(filters)
        if not data: return {}
        
        daily = defaultdict(float)
        monthly = defaultdict(float)
        quantity = defaultdict(int)
        invoice_set = defaultdict(set)
        hourly = defaultdict(float)
        weekday = defaultdict(float)
        
        for row in data:
            d_str = row['Date'].strftime('%Y-%m-%d')
            m_str = row['Date'].strftime('%Y-%m')
            hr = row['Time'].split(':')[0] if row['Time'] else '00'
            wd = row['Date'].strftime('%A')
            sp = row['Sold Price']
            
            daily[d_str] += sp
            monthly[m_str] += sp
            quantity[d_str] += row['QTY']
            invoice_set[d_str].add(row['Invoice Number'])
            hourly[hr] += sp
            weekday[wd] += sp
            
        invoice = {k: len(v) for k, v in invoice_set.items()}
        
        cats = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        weekday_list = [{'Weekday': d, 'Sold Price': weekday[d]} for d in cats if d in weekday]
        
        highest_day = max(daily.items(), key=lambda x: x[1])[0] if daily else ''
        lowest_day = min(daily.items(), key=lambda x: x[1])[0] if daily else ''
        peak_hour = max(hourly.items(), key=lambda x: x[1])[0] if hourly else ''
        best_month = max(monthly.items(), key=lambda x: x[1])[0] if monthly else ''
        
        return {
            'daily': [{'Date_str': k, 'Sold Price': v} for k, v in sorted(daily.items())],
            'monthly': [{'Month_str': k, 'Sold Price': v} for k, v in sorted(monthly.items())],
            'quantity': [{'Date_str': k, 'QTY': v} for k, v in sorted(quantity.items())],
            'invoice': [{'Date_str': k, 'Invoice Number': v} for k, v in sorted(invoice.items())],
            'hourly': [{'Hour': k, 'Sold Price': v} for k, v in sorted(hourly.items())],
            'weekday': weekday_list,
            'insights': {
                'highest_sales_day': highest_day,
                'lowest_sales_day': lowest_day,
                'peak_sales_hour': peak_hour,
                'best_month': best_month,
            }
        }
        
    def get_group_performance(self, filters, group_by_col):
        data = self.apply_filters(filters)
        if not data: return []
        
        groups = defaultdict(lambda: {'Sales': 0.0, 'Quantity': 0, 'Invoices': set(), 'FinanceSales': 0.0, 'TotalDiscount': 0.0, 'TotalBuyBack': 0.0})
        
        for row in data:
            g = row.get(group_by_col, 'Unknown')
            groups[g]['Sales'] += row['Sold Price']
            groups[g]['Quantity'] += row['QTY']
            groups[g]['Invoices'].add(row['Invoice Number'])
            if row['MOP'] == 'EMI':
                groups[g]['FinanceSales'] += row['Sold Price']
            groups[g]['TotalDiscount'] += (row['Direct Discount'] + row['Indirect Discount'])
            groups[g]['TotalBuyBack'] += row['BuyBack Amount']
            
        result = []
        for k, v in groups.items():
            inv_count = len(v['Invoices'])
            result.append({
                group_by_col: k,
                'Sales': v['Sales'],
                'Quantity': v['Quantity'],
                'Invoices': inv_count,
                'FinanceSales': v['FinanceSales'],
                'TotalDiscount': v['TotalDiscount'],
                'TotalBuyBack': v['TotalBuyBack'],
                'AverageBillValue': v['Sales'] / inv_count if inv_count else 0,
                'FinancePenetration': (v['FinanceSales'] / v['Sales'] * 100) if v['Sales'] else 0
            })
            
        result.sort(key=lambda x: x['Sales'], reverse=True)
        return result

    def get_cohort_analysis(self, filters):
        data = self.apply_filters(filters)
        if not data: return {'max_months': 0, 'cohorts': []}
        
        customer_first_month = {}
        for row in self.data:
            cust_id = row.get('Customer Mobile')
            if not cust_id: continue
            
            month_str = row['Date'].strftime('%Y-%m')
            if cust_id not in customer_first_month or row['Date'] < customer_first_month[cust_id]['date']:
                customer_first_month[cust_id] = {'date': row['Date'], 'month': month_str}
                
        cohorts = defaultdict(lambda: defaultdict(set))
        for row in data:
            cust_id = row.get('Customer Mobile')
            if not cust_id: continue
            
            cohort_month = customer_first_month[cust_id]['month']
            activity_month = row['Date'].strftime('%Y-%m')
            cohorts[cohort_month][activity_month].add(cust_id)
            
        result = []
        max_month_idx = 0
        
        for c_month in sorted(cohorts.keys()):
            c_y, c_m = map(int, c_month.split('-'))
            
            m0_size = len(cohorts[c_month].get(c_month, set()))
            if m0_size == 0: 
                m0_size = len(set().union(*cohorts[c_month].values()))
                
            row_data = {
                'cohort': c_month,
                'size': m0_size,
                'retention': {}
            }

            for a_month in cohorts[c_month].keys():
                a_y, a_m = map(int, a_month.split('-'))
                m_diff = (a_y - c_y) * 12 + (a_m - c_m)
                
                if m_diff > max_month_idx: max_month_idx = m_diff
                
                active_custs = len(cohorts[c_month][a_month])
                pct = (active_custs / m0_size * 100) if m0_size > 0 else 0
                
                row_data['retention'][f"M{m_diff}"] = {
                    'count': active_custs,
                    'percentage': round(pct, 1)
                }
            result.append(row_data)
            
        return {'max_months': max_month_idx, 'cohorts': result}

    def get_customer_analysis(self, filters):
        data = self.apply_filters(filters)
        if not data: return []
        
        # Track unique visit dates for each customer
        customer_visits = defaultdict(set)
        for row in data:
            cust_id = row.get('Customer Mobile')
            if not cust_id: continue
            
            # Exclude sale returns (negative quantity or price)
            if row.get('QTY', 0) < 0 or row.get('Sold Price', 0) < 0:
                continue
            
            # Use YYYY-MM-DD to count unique days
            date_str = row['Date'].strftime('%Y-%m-%d')
            customer_visits[cust_id].add(date_str)
            
        # Format for frontend
        result = []
        
        # We need to map frequency to a list of customer IDs
        freq_to_customers = defaultdict(list)
        for cust_id, visits in customer_visits.items():
            num_visits = len(visits)
            freq_to_customers[num_visits].append(cust_id)
            
        for visits, customers in sorted(freq_to_customers.items()):
            label = f"{visits} Timer{'s' if visits > 1 else ''}"
            result.append({
                'visits': visits,
                'label': label,
                'customers': len(customers),
                'mobiles': customers
            })
            
        return {'data': result}

data_service = DataService()
