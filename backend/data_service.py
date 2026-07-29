import csv
import os
from datetime import datetime
from collections import defaultdict

class DataService:
    def __init__(self, file_path='sales_data.csv'):
        self.file_path = file_path
        self.data = []
        self.headers = []
        self.load_data()

    def load_data(self, file_path=None):
        if file_path:
            self.file_path = file_path
        if os.path.exists(self.file_path):
            self.data = []
            
            if self.file_path.endswith('.xlsx'):
                import openpyxl
                wb = openpyxl.load_workbook(self.file_path, data_only=True, read_only=True)
                ws = wb.active
                rows_iter = ws.iter_rows(values_only=True)
                rows_iter = ws.iter_rows(values_only=True)
                header_row = None
                for row in rows_iter:
                    row_strs = [str(x).strip().lower() for x in row if x]
                    if 'date' in row_strs or 'qty' in row_strs or 'sold price' in row_strs:
                        self.headers = [str(x).strip() if x else '' for x in row]
                        header_row = self.headers
                        break
                        
                if header_row:
                    for row in rows_iter:
                        if not any(row): continue
                        row_dict = dict(zip(header_row, row))
                        self._parse_row(row_dict)
                wb.close()
            else:
                try:
                    with open(self.file_path, mode='r', encoding='utf-8-sig', errors='replace') as f:
                        # Auto-detect the delimiter
                        sample = f.read(4096)
                        f.seek(0)
                        try:
                            dialect = csv.Sniffer().sniff(sample)
                        except:
                            dialect = csv.excel # fallback
                            
                        reader = csv.reader(f, dialect=dialect)
                        header_row = None
                        for row in reader:
                            row_strs = [str(x).strip().lower() for x in row if x]
                            if 'date' in row_strs or 'qty' in row_strs or 'sold price' in row_strs:
                                self.headers = [str(x).strip() if x else '' for x in row]
                                header_row = self.headers
                                break
                                
                        if header_row:
                            for row in reader:
                                if not any(row): continue
                                row_dict = dict(zip(header_row, row))
                                self._parse_row(row_dict)
                except Exception as e:
                    print(f"Error reading CSV: {e}")
                    return False
            return True
        return False

    def _parse_row(self, row):
        # Clean headers (strip spaces)
        clean_row = {str(k).strip(): v for k, v in row.items() if k is not None}
        
        # Handle datetime from Excel or CSV
        raw_date = clean_row.get('Date')
        if isinstance(raw_date, datetime):
            date_val = raw_date
        elif isinstance(raw_date, (int, float)):
            # Excel date serial number
            from datetime import timedelta
            date_val = datetime(1899, 12, 30) + timedelta(days=raw_date)
        elif isinstance(raw_date, str):
            s = str(raw_date).strip()[:10].replace('/', '-')
            formats = ["%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y", "%Y-%d-%m", "%d-%m-%y", "%m-%d-%y"]
            parsed = False
            for fmt in formats:
                try:
                    date_val = datetime.strptime(s, fmt)
                    parsed = True
                    break
                except:
                    pass
            if not parsed:
                date_val = datetime.now()
        else:
            date_val = datetime.now()
            
        clean_row['Date'] = date_val
        
        # Ensure numeric fields are floats/ints
        def safe_float(v):
            try: return float(v)
            except: return 0.0
            
        def safe_int(v):
            try: return int(v)
            except: return 0

        clean_row['Sold Price'] = safe_float(clean_row.get('Sold Price'))
        clean_row['QTY'] = safe_int(clean_row.get('QTY'))
        clean_row['Finance'] = safe_float(clean_row.get('Finance'))
        clean_row['Direct Discount'] = safe_float(clean_row.get('Direct Discount'))
        clean_row['Indirect Discount'] = safe_float(clean_row.get('Indirect Discount'))
        clean_row['BuyBack Amount'] = safe_float(clean_row.get('BuyBack Amount'))
        
        # Default string values to '' instead of None to prevent JS rendering 'null' and strip them
        for k in ['RBM', 'BDM', 'Branch', 'State', 'Category', 'Item Category', 'Brand', 'Staff', 'Financier', 'MOP', 'Invoice Number', 'Customer Mobile', 'Pincode']:
            if k not in clean_row or clean_row[k] is None:
                clean_row[k] = ''
            else:
                val = str(clean_row[k]).strip()
                if k == 'Item Category':
                    val_upper = val.upper()
                    if val_upper.startswith('REFRIGERATOR'):
                        val = 'REFRIGERATOR'
                    elif val_upper.startswith('WASHING MACHINE'):
                        val = 'WASHING MACHINE'
                    elif val_upper.startswith('TV 18'):
                        val = 'TV'
                    elif val_upper.startswith('AC INDOOR'):
                        val = 'AIR CONDITIONER'
                clean_row[k] = val
                
        self.data.append(clean_row)

    def get_filters(self):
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
