const API_BASE = window.location.hostname.includes('netlify.app') 
    ? 'YOUR_RENDER_URL_HERE/api' // We will update this later if they use Netlify
    : '/api'; // Use relative path when hosted on Render


// Initialize Lucide Icons
lucide.createIcons();

// Global Chart configurations
Chart.defaults.color = '#94a3b8';
Chart.defaults.font.family = 'Inter';
if (Chart.defaults.scale) {
    Chart.defaults.scale.grid.color = 'rgba(255, 255, 255, 0.05)';
    Chart.defaults.scale.grid.borderColor = 'rgba(255, 255, 255, 0.1)';
}
Chart.defaults.plugins.tooltip.backgroundColor = 'rgba(8, 15, 30, 0.9)';
Chart.defaults.plugins.tooltip.titleColor = '#f8fafc';
Chart.defaults.plugins.tooltip.bodyColor = '#e2e8f0';
Chart.defaults.plugins.tooltip.borderColor = 'rgba(255, 255, 255, 0.1)';
Chart.defaults.plugins.tooltip.borderWidth = 1;

const chartInstances = {};

// Navigation Logic
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        const target = e.currentTarget;
        target.classList.add('active');
        
        document.querySelectorAll('.dashboard-section').forEach(sec => sec.classList.remove('active-section'));
        document.getElementById(target.dataset.section).classList.add('active-section');
        
        // Load data for section if needed
        loadData();
    });
});

// Formatters
const formatCurrency = (val) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(val || 0);
const formatNumber = (val) => new Intl.NumberFormat('en-IN').format(val || 0);
const formatPercent = (val) => (val || 0).toFixed(2) + '%';

async function fetchAPI(endpoint, params = {}) {
    const url = new URL(`${API_BASE}${endpoint}`, window.location.origin);
    Object.keys(params).forEach(key => {
        if(params[key]) url.searchParams.append(key, params[key]);
    });
    url.searchParams.append('_t', new Date().getTime()); // cache busting
    try {
        const response = await fetch(url);
        return await response.json();
    } catch (error) {
        console.error("API Error:", error);
        return null;
    }
}

function getFilterParams() {
    return {
        start_date: document.getElementById('filter-start-date').value,
        end_date: document.getElementById('filter-end-date').value,
        rbm: document.getElementById('filter-rbm').value,
        bdm: document.getElementById('filter-bdm').value,
        branch: document.getElementById('filter-branch').value
    };
}

async function loadFilters() {
    const filters = await fetchAPI('/filters');
    if (!filters) return;
    
    document.getElementById('filter-start-date').value = filters.min_date;
    document.getElementById('filter-end-date').value = filters.max_date;
    
    const populateSelect = (id, options) => {
        const select = document.getElementById(id);
        if (!select) return;
        select.innerHTML = '<option value="">All</option>';
        options.forEach(opt => {
            select.innerHTML += `<option value="${opt}">${opt}</option>`;
        });
    };
    
    populateSelect('filter-rbm', filters.rbm);
    populateSelect('filter-bdm', filters.bdm);
    populateSelect('filter-branch', filters.branch);
}

document.getElementById('apply-filters').addEventListener('click', loadData);

// CSV Upload Logic
const uploadBtn = document.getElementById('upload-btn');
const csvUploadInput = document.getElementById('csv-upload');

if (uploadBtn && csvUploadInput) {
    uploadBtn.addEventListener('click', () => csvUploadInput.click());
    
    csvUploadInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        
        const originalText = uploadBtn.innerHTML;
        uploadBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Uploading...';
        
        const overlayBtn = document.getElementById('overlay-upload-btn');
        let originalOverlayText = '';
        if(overlayBtn) {
            originalOverlayText = overlayBtn.innerHTML;
            overlayBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Uploading...';
            overlayBtn.disabled = true;
        }
        
        lucide.createIcons();
        
        let fileToUpload = file;
        
        if (file.name.toLowerCase().endsWith('.csv')) {
            try {
                uploadBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Compressing...';
                if(overlayBtn) {
                    overlayBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Compressing...';
                }
                lucide.createIcons();
                
                // Allow UI to update before blocking main thread with compression
                await new Promise(resolve => setTimeout(resolve, 50));
                
                const arrayBuffer = await file.arrayBuffer();
                const compressed = pako.gzip(new Uint8Array(arrayBuffer));
                fileToUpload = new File([compressed], file.name + '.gz', { type: 'application/gzip' });
            } catch (err) {
                console.error("Frontend compression failed, uploading original", err);
            }
        }
        
        uploadBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Uploading...';
        if(overlayBtn) {
            overlayBtn.innerHTML = '<i data-lucide="loader" class="spin"></i> Uploading...';
        }
        lucide.createIcons();
        
        const formData = new FormData();
        formData.append('file', fileToUpload);
        
        try {
            const response = await fetch(`${API_BASE}/upload`, {
                method: 'POST',
                body: formData
            });
            const result = await response.json();
            
            if (response.ok) {
                alert('Data uploaded successfully!');
                const hasData = await checkDataStatus();
                if (hasData) {
                    await loadFilters();
                    loadData();
                }
            } else {
                alert('Upload failed: ' + result.message);
            }
        } catch (error) {
            console.error('Upload Error:', error);
            alert('An error occurred during upload. Check console or wait a few minutes and try again.');
        } finally {
            uploadBtn.innerHTML = originalText;
            if(overlayBtn) {
                overlayBtn.innerHTML = originalOverlayText;
                overlayBtn.disabled = false;
            }
            lucide.createIcons();
            csvUploadInput.value = ''; // reset
        }
    });
}

function renderKPICard(container, title, value, iconName = 'trending-up') {
    container.innerHTML += `
        <div class="kpi-card">
            <div class="kpi-header">
                <div class="kpi-title">${title}</div>
                <i data-lucide="${iconName}" class="kpi-icon"></i>
            </div>
            <div class="kpi-value">${value}</div>
        </div>
    `;
}

function renderChart(canvasId, type, data, options = {}) {
    if (chartInstances[canvasId]) {
        chartInstances[canvasId].destroy();
    }
    const ctx = document.getElementById(canvasId).getContext('2d');
    chartInstances[canvasId] = new Chart(ctx, {
        type: type,
        data: data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            ...options
        }
    });
}

function createChartGradient(ctx, colorStart, colorEnd) {
    const gradient = ctx.createLinearGradient(0, 0, 0, 400);
    gradient.addColorStop(0, colorStart);
    gradient.addColorStop(1, colorEnd);
    return gradient;
}

async function loadExecutiveSummary(params) {
    const data = await fetchAPI('/executive-summary', params);
    if (!data) return;
    
    const container = document.getElementById('kpi-grid-exec');
    container.innerHTML = '';
    
    renderKPICard(container, 'Total Sales Value', formatCurrency(data['Total Sales Value']), 'indian-rupee');
    renderKPICard(container, 'Total Quantity Sold', formatNumber(data['Total Quantity Sold']), 'shopping-cart');
    renderKPICard(container, 'Total Invoices', formatNumber(data['Total Invoices']), 'file-text');
    renderKPICard(container, 'Avg Bill Value', formatCurrency(data['Average Bill Value']), 'receipt');
    renderKPICard(container, 'Avg Selling Price', formatCurrency(data['Average Selling Price']), 'tag');
    
    // Call lucide icon replacement for the new cards
    lucide.createIcons();
    
    // Fetch and render the monthly sales chart
    const trendData = await fetchAPI('/sales-trend', params);
    if (trendData && trendData.monthly) {
        const ctxExec = document.getElementById('execMonthlySalesChart').getContext('2d');
        const gradExec = createChartGradient(ctxExec, 'rgba(59, 130, 246, 0.4)', 'rgba(59, 130, 246, 0.0)');
        
        renderChart('execMonthlySalesChart', 'line', {
            labels: trendData.monthly.map(d => d.Month_str),
            datasets: [{
                label: 'Monthly Sales',
                data: trendData.monthly.map(d => d['Sold Price']),
                borderColor: '#3b82f6',
                backgroundColor: gradExec,
                fill: true,
                tension: 0.4,
                pointBackgroundColor: '#ffffff',
                pointBorderColor: '#3b82f6',
                pointBorderWidth: 2,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        }, { plugins: { title: { display: true, text: 'Monthly Sales Trend', color: '#0f172a' } } });
    }
}

async function loadSalesTrend(params) {
    const data = await fetchAPI('/sales-trend', params);
    if (!data) return;
    
    const ctxDaily = document.getElementById('dailySalesChart').getContext('2d');
    const gradDaily = createChartGradient(ctxDaily, 'rgba(59, 130, 246, 0.5)', 'rgba(59, 130, 246, 0.0)');
    
    renderChart('dailySalesChart', 'line', {
        labels: data.daily.map(d => d.Date_str),
        datasets: [{
            label: 'Daily Sales',
            data: data.daily.map(d => d['Sold Price']),
            borderColor: '#3b82f6',
            backgroundColor: gradDaily,
            fill: true,
            tension: 0.4
        }]
    }, { plugins: { title: { display: true, text: 'Daily Sales Trend', color: '#0f172a' } } });

    renderChart('qtyTrendChart', 'line', {
        labels: data.quantity.map(d => d.Date_str),
        datasets: [{
            label: 'Quantity',
            data: data.quantity.map(d => d.QTY),
            borderColor: '#10b981',
            tension: 0.4
        }]
    }, { plugins: { title: { display: true, text: 'Quantity Trend', color: '#0f172a' } } });
    
    renderChart('hourlySalesChart', 'bar', {
        labels: data.hourly.map(d => d.Hour + ':00'),
        datasets: [{
            label: 'Sales by Hour',
            data: data.hourly.map(d => d['Sold Price']),
            backgroundColor: '#f59e0b',
        }]
    }, { plugins: { title: { display: true, text: 'Peak Sales Hour', color: '#0f172a' } } });
    
    const totalWeekdaySales = data.weekday.reduce((sum, d) => sum + d['Sold Price'], 0);
    
    renderChart('weekdaySalesChart', 'doughnut', {
        labels: data.weekday.map(d => {
            const pct = totalWeekdaySales ? ((d['Sold Price'] / totalWeekdaySales) * 100).toFixed(1) : 0;
            return `${d.Weekday} (${pct}%)`;
        }),
        datasets: [{
            data: data.weekday.map(d => d['Sold Price']),
            backgroundColor: ['#3b82f6', '#8b5cf6', '#ec4899', '#f43f5e', '#f59e0b', '#10b981', '#14b8a6'],
            borderWidth: 0,
            hoverOffset: 6
        }]
    }, { plugins: { title: { display: true, text: 'Weekday Sales Analysis', color: '#0f172a' }, legend: { display: true, position: 'right', labels: {color: '#64748b', font: {size: 11}} } } });
}

async function loadPerformanceData(endpoint, tableId, cols, params) {
    const response = await fetchAPI(endpoint, params);
    const data = response?.data || response;
    if (!data || !Array.isArray(data)) return;
    
    const tbody = document.querySelector(`#${tableId} tbody`);
    if(tbody) {
        tbody.innerHTML = '';
        data.forEach(row => {
            const tr = document.createElement('tr');
            cols.forEach(col => {
                const td = document.createElement('td');
                let val = row[col.key];
                if(col.format === 'currency') val = formatCurrency(val);
                if(col.format === 'number') val = formatNumber(val);
                if(col.format === 'percent') val = formatPercent(val);
                td.textContent = val;
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    }
    return data;
}

async function loadStorePerformance(params) {
    const data = await loadPerformanceData('/performance/store', 'store-table', [
        {key: 'Branch', format: 'string'},
        {key: 'Sales', format: 'currency'},
        {key: 'Quantity', format: 'number'},
        {key: 'Invoices', format: 'number'},
        {key: 'AverageBillValue', format: 'currency'},
        {key: 'FinancePenetration', format: 'percent'},
        {key: 'TotalDiscount', format: 'currency'},
        {key: 'TotalBuyBack', format: 'currency'}
    ], params);
    
    if(data) {
        renderChart('storeSalesChart', 'bar', {
            labels: data.slice(0,10).map(d => d.Branch),
            datasets: [{
                data: data.slice(0,10).map(d => d.Sales),
                backgroundColor: '#3b82f6',
                borderRadius: 4
            }]
        }, { indexAxis: 'y', plugins: { title: { display: true, text: 'Top 10 Stores by Sales', color: '#0f172a' } } });
        
        const qtySorted = [...data].sort((a,b) => b.Quantity - a.Quantity).slice(0,10);
        renderChart('storeQtyChart', 'bar', {
            labels: qtySorted.map(d => d.Branch),
            datasets: [{
                data: qtySorted.map(d => d.Quantity),
                backgroundColor: '#10b981',
                borderRadius: 4
            }]
        }, { indexAxis: 'y', plugins: { title: { display: true, text: 'Top 10 Stores by Quantity', color: '#f8fafc' } } });
    }
}

async function loadRBMMPerformance(params) {
    const data = await loadPerformanceData('/performance/rbm', 'rbm-table', [
        {key: 'RBM', format: 'string'},
        {key: 'Sales', format: 'currency'},
        {key: 'Quantity', format: 'number'},
        {key: 'Invoices', format: 'number'},
        {key: 'AverageBillValue', format: 'currency'},
        {key: 'FinancePenetration', format: 'percent'}
    ], params);
    
    if(data) {
        renderChart('rbmSalesChart', 'bar', {
            labels: data.map(d => d.RBM),
            datasets: [{
                data: data.map(d => d.Sales),
                backgroundColor: '#8b5cf6',
                borderRadius: 4
            }]
        }, { plugins: { title: { display: true, text: 'RBM-wise Sales', color: '#0f172a' } } });
    }
}

async function loadBDMPerformance(params) {
    await loadPerformanceData('/performance/bdm', 'bdm-table', [
        {key: 'BDM', format: 'string'},
        {key: 'Sales', format: 'currency'},
        {key: 'Quantity', format: 'number'},
        {key: 'Invoices', format: 'number'},
        {key: 'AverageBillValue', format: 'currency'},
        {key: 'FinancePenetration', format: 'percent'}
    ], params);
}

let currentStaffData = [];

async function loadStaffPerformance(params) {
    const response = await fetchAPI('/performance/staff', params);
    currentStaffData = response?.data || response || [];
    renderStaffTable();
}

function renderStaffTable() {
    const sort = document.getElementById('staff-sort')?.value || 'sales-desc';
    let sorted = [...currentStaffData];
    
    if (sort === 'sales-desc') sorted.sort((a,b) => b.Sales - a.Sales);
    if (sort === 'sales-asc') sorted.sort((a,b) => a.Sales - b.Sales);
    if (sort === 'qty-desc') sorted.sort((a,b) => b.Quantity - a.Quantity);
    if (sort === 'qty-asc') sorted.sort((a,b) => a.Quantity - b.Quantity);
    
    const tbody = document.querySelector('#staff-table tbody');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    sorted.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${row.Staff}</td>
            <td>${formatCurrency(row.Sales)}</td>
            <td>${formatNumber(row.Quantity)}</td>
            <td>${formatNumber(row.Invoices)}</td>
            <td>${formatCurrency(row.AverageBillValue)}</td>
        `;
        tbody.appendChild(tr);
    });
}

document.getElementById('staff-sort')?.addEventListener('change', renderStaffTable);

let currentCategoryData = [];
let categoryFilterOptionsLoaded = false;

async function loadCategoryPerformance(params) {
    if (!categoryFilterOptionsLoaded) {
        const filtersData = await fetchAPI('/filters');
        if (filtersData && filtersData.item_category) {
            const datalist = document.getElementById('category-options');
            if (datalist) {
                datalist.innerHTML = '';
                filtersData.item_category.forEach(cat => {
                    datalist.innerHTML += `<option value="${cat}">`;
                });
                categoryFilterOptionsLoaded = true;
            }
        }
    }

    const selectedCategory = document.getElementById('category-filter')?.value;
    const group = selectedCategory ? 'brand' : 'item_category';
    
    let apiParams = { ...params };
    if (selectedCategory) {
        apiParams.item_category = selectedCategory;
    }

    const response = await fetchAPI(`/performance/${group}`, apiParams);
    currentCategoryData = response?.data || response || [];
    
    const headerEl = document.getElementById('category-table-header');
    if (headerEl) headerEl.textContent = selectedCategory ? 'Brand' : 'Item Category';
    
    renderCategoryTable(selectedCategory ? 'Brand' : 'Item Category');
}

function renderCategoryTable(keyName) {
    const sort = document.getElementById('category-sort')?.value || 'sales-desc';
    let sorted = [...currentCategoryData];
    
    if (sort === 'sales-desc') sorted.sort((a,b) => b.Sales - a.Sales);
    if (sort === 'sales-asc') sorted.sort((a,b) => a.Sales - b.Sales);
    if (sort === 'qty-desc') sorted.sort((a,b) => b.Quantity - a.Quantity);
    if (sort === 'qty-asc') sorted.sort((a,b) => a.Quantity - b.Quantity);
    
    const tbody = document.querySelector('#category-table tbody');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    sorted.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${row[keyName]}</td>
            <td>${formatCurrency(row.Sales)}</td>
            <td>${formatNumber(row.Quantity)}</td>
            <td>${formatNumber(row.Invoices)}</td>
            <td>${formatCurrency(row.AverageBillValue)}</td>
        `;
        tbody.appendChild(tr);
    });
}

document.getElementById('category-filter')?.addEventListener('change', () => {
    loadCategoryPerformance(getFilterParams());
});
document.getElementById('category-sort')?.addEventListener('change', () => renderCategoryTable(
    document.getElementById('category-filter').value ? 'Brand' : 'Category'
));

let currentGeographyData = [];

async function loadCohortAnalysis(params) {
    const response = await fetchAPI('/cohort', params);
    const maxMonths = response.max_months || 0;
    const cohorts = response.cohorts || [];
    
    const thead = document.querySelector('#cohort-table thead');
    const tbody = document.querySelector('#cohort-table tbody');
    if (!thead || !tbody) return;
    
    // Generate headers
    let headers = `<tr>
        <th>Cohort</th>
        <th>Size</th>`;
    for (let i = 0; i <= maxMonths; i++) {
        headers += `<th>Month ${i}</th>`;
    }
    headers += `</tr>`;
    thead.innerHTML = headers;
    
    // Generate rows
    tbody.innerHTML = '';
    cohorts.forEach(c => {
        let rowHtml = `<tr>
            <td style="font-weight: 600;">${c.cohort}</td>
            <td>${c.size}</td>`;
            
        for (let i = 0; i <= maxMonths; i++) {
            const mData = c.retention[`M${i}`];
            if (mData) {
                const pct = mData.percentage;
                // Add color shading based on percentage
                let bgOpacity = (pct / 100) * 0.8; 
                // Ensure there is some visible background if it's > 0
                if (pct > 0 && bgOpacity < 0.1) bgOpacity = 0.1;
                
                // Color style: Using the primary blue color with varying opacity
                const bgStyle = pct > 0 ? `background-color: rgba(67, 24, 255, ${bgOpacity}); color: ${bgOpacity > 0.4 ? 'white' : 'var(--text-primary)'};` : '';
                
                rowHtml += `<td style="text-align: center; ${bgStyle}">
                    <div style="font-weight: 600;">${pct}%</div>
                    <div style="font-size: 0.75rem; opacity: 0.8;">${formatNumber(mData.count)}</div>
                </td>`;
            } else {
                rowHtml += `<td style="text-align: center; color: var(--border-color);">-</td>`;
            }
        }
        rowHtml += `</tr>`;
        tbody.innerHTML += rowHtml;
    });
}

async function loadGeographical(params) {
    const response = await fetchAPI('/performance/pincode', params);
    currentGeographyData = response?.data || response || [];
    renderGeographyTable();
}

function renderGeographyTable() {
    const sort = document.getElementById('geography-sort')?.value || 'sales-desc';
    let sorted = [...currentGeographyData];
    
    if (sort === 'sales-desc') sorted.sort((a,b) => b.Sales - a.Sales);
    if (sort === 'sales-asc') sorted.sort((a,b) => a.Sales - b.Sales);
    if (sort === 'qty-desc') sorted.sort((a,b) => b.Quantity - a.Quantity);
    if (sort === 'qty-asc') sorted.sort((a,b) => a.Quantity - b.Quantity);
    
    const tbody = document.querySelector('#geography-table tbody');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    sorted.forEach(row => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${row.Pincode || 'Unknown'}</td>
            <td>${formatCurrency(row.Sales)}</td>
            <td>${formatNumber(row.Quantity)}</td>
            <td>${formatNumber(row.Invoices)}</td>
            <td>${formatCurrency(row.AverageBillValue)}</td>
        `;
        tbody.appendChild(tr);
    });
}

document.getElementById('geography-sort')?.addEventListener('change', renderGeographyTable);

window.customerDataCache = {};

function downloadCustomerList(visitsKey) {
    const data = window.customerDataCache[visitsKey];
    if (!data || !data.mobiles || data.mobiles.length === 0) return;
    
    // Create CSV content
    let csvContent = "data:text/csv;charset=utf-8,Customer Mobile\n";
    data.mobiles.forEach(mobile => {
        csvContent += `${mobile}\n`;
    });
    
    // Trigger download
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `customers_${data.label.replace(/\s+/g, '_').toLowerCase()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

async function loadCustomerAnalysis(params) {
    const response = await fetchAPI('/customer', params);
    const data = response?.data || response || [];
    
    const tbody = document.querySelector('#customer-table tbody');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    window.customerDataCache = {};
    
    data.forEach(row => {
        window.customerDataCache[row.visits] = row;
        
        tbody.innerHTML += `<tr>
            <td style="font-weight: 600;">${row.label}</td>
            <td>${formatNumber(row.customers)}</td>
            <td style="text-align: right;">
                <button onclick="downloadCustomerList(${row.visits})" class="primary-btn" style="padding: 6px 12px; font-size: 0.8rem; display: inline-flex;">
                    <i data-lucide="download" style="width: 14px; height: 14px;"></i> Download List
                </button>
            </td>
        </tr>`;
    });
    lucide.createIcons();
}

async function loadManagementSummary(params) {
    const exec = await fetchAPI('/executive-summary', params);
    const storeRes = await fetchAPI('/performance/store', params);
    const rbmRes = await fetchAPI('/performance/rbm', params);
    const bdmRes = await fetchAPI('/performance/bdm', params);
    const staffRes = await fetchAPI('/performance/staff', params);
    
    const store = storeRes?.data || [];
    const rbm = rbmRes?.data || [];
    const bdm = bdmRes?.data || [];
    const staff = staffRes?.data || [];
    
    if (!exec || store.length === 0) return;
    
    const container = document.getElementById('kpi-grid-mgmt');
    if(!container) return;
    container.innerHTML = '';
    
    renderKPICard(container, 'Total Sales', formatCurrency(exec['Total Sales Value']));
    renderKPICard(container, 'Top Store', store[0]?.Branch || 'N/A');
    renderKPICard(container, 'Top RBM', rbm[0]?.RBM || 'N/A');
    renderKPICard(container, 'Top BDM', bdm[0]?.BDM || 'N/A');
    renderKPICard(container, 'Top Staff', staff[0]?.Staff || 'N/A');
    renderKPICard(container, 'Finance Penetration', formatPercent(exec['Finance Penetration %']));
}

async function loadData() {
    const params = getFilterParams();
    const activeSection = document.querySelector('.dashboard-section.active-section').id;
    
    if (activeSection === 'sec-exec-summary') await loadExecutiveSummary(params);
    if (activeSection === 'sec-sales-trend') await loadSalesTrend(params);
    if (activeSection === 'sec-store') await loadStorePerformance(params);
    if (activeSection === 'sec-rbm') await loadRBMMPerformance(params);
    if (activeSection === 'sec-bdm') await loadBDMPerformance(params);
    if (activeSection === 'sec-staff') await loadStaffPerformance(params);
    if (activeSection === 'sec-cohort') await loadCohortAnalysis(params);
    if (activeSection === 'sec-category') await loadCategoryPerformance(params);
    if (activeSection === 'sec-geography') await loadGeographical(params);
    if (activeSection === 'sec-customer') await loadCustomerAnalysis(params);
    if (activeSection === 'sec-management') await loadManagementSummary(params);
}

async function checkDataStatus() {
    const filters = await fetchAPI('/filters');
    const overlay = document.getElementById('welcome-overlay');
    if (!filters || filters.min_date === '') {
        overlay.classList.add('active');
        return false;
    } else {
        overlay.classList.remove('active');
        return true;
    }
}

// Init
window.addEventListener('DOMContentLoaded', async () => {
    const hasData = await checkDataStatus();
    if (hasData) {
        await loadFilters();
        loadData();
    }
});
