import { useEffect, useMemo, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { api } from '../api';
import OperatorTables from '../components/OperatorTables';

const EMAIL_SYNC_INTERVAL_MS = 310_000;

function parseIndonesianNumber(value) {
    const normalized = value.trim().replace(/\s/g, '');
    if (!normalized) return null;

    const hasComma = normalized.includes(',');
    const isGroupedInteger = /^\d{1,3}(?:\.\d{3})+$/.test(normalized);
    const canonical = hasComma
        ? normalized.replace(/\./g, '').replace(',', '.')
        : isGroupedInteger
            ? normalized.replace(/\./g, '')
            : normalized;
    if (!/^\d+(?:\.\d+)?$/.test(canonical)) return null;

    const parsed = Number(canonical);
    return Number.isFinite(parsed) ? parsed : null;
}

export default function DailyPage() {
    const {
        dashboard,
        selectedDate,
        rangeStartDate,
        rangeEndDate,
        setRangeStartDate,
        setRangeEndDate,
        refreshDashboard,
        refreshForecast,
        forecastRefreshKey,
        canEdit,
        canSyncDailySales,
    } = useOutletContext();
    const [file, setFile] = useState(null);
    const [fileInputKey, setFileInputKey] = useState(0);
    const [notice, setNotice] = useState(null);
    const [busy, setBusy] = useState(false);
    const [previewBusy, setPreviewBusy] = useState(false);
    const [fobSaving, setFobSaving] = useState(false);
    const [editingFob, setEditingFob] = useState(null);
    const [fobDeleteTarget, setFobDeleteTarget] = useState(null);
    const [forecastFobEdit, setForecastFobEdit] = useState(null);
    const [forecastFobSaving, setForecastFobSaving] = useState(false);
    const [customerMappings, setCustomerMappings] = useState([]);
    const [masterCustomers, setMasterCustomers] = useState([]);
    const [statusCustomerKey, setStatusCustomerKey] = useState('');
    const [statusOperator, setStatusOperator] = useState('');
    const [offFromDate, setOffFromDate] = useState('');
    const [statusSaving, setStatusSaving] = useState(false);
    const [fobForm, setFobForm] = useState({ date: selectedDate ?? '', customer: '', operator: 'SETU', so: '', actual: '' });
    const [monthlySummary, setMonthlySummary] = useState(null);
    const [importPreview, setImportPreview] = useState(null);
    const [forecastCustomerMappings, setForecastCustomerMappings] = useState({});
    const [forecastCustomerRegionOperators, setForecastCustomerRegionOperators] = useState({});
    const [forecastMappingBusy, setForecastMappingBusy] = useState(false);
    const [summaryError, setSummaryError] = useState('');
    const [summaryLoading, setSummaryLoading] = useState(false);
    const [exportLoading, setExportLoading] = useState(false);
    const [emailSyncStatus, setEmailSyncStatus] = useState(null);
    const [periodRows, setPeriodRows] = useState([]);
    const [periodSalesOrderUnmapped, setPeriodSalesOrderUnmapped] = useState([]);
    const [periodError, setPeriodError] = useState('');
    const [periodLoading, setPeriodLoading] = useState(false);
    const refreshDashboardRef = useRef(refreshDashboard);
    const isDateRange = Boolean(rangeStartDate && rangeEndDate && rangeStartDate !== rangeEndDate);
    const unmappedCount = customerMappings.filter((item) => !item.operator).length;
    const autoMappedCount = customerMappings.filter((item) => !item.requiresMapping).length;
    const manualMappedCount = customerMappings.filter((item) => item.requiresMapping && item.operator).length;
    const parsedSo = parseIndonesianNumber(fobForm.so);
    const parsedActual = parseIndonesianNumber(fobForm.actual);
    const fobDiff = (parsedActual ?? 0) - (parsedSo ?? 0);
    const formatFobNumber = (value) => new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 }).format(value);
    const selectedStatusCustomer = masterCustomers.find(
        (customer) => customer.customer_key === statusCustomerKey,
    );

    useEffect(() => {
        if (!canEdit) return undefined;

        let active = true;
        api('/api/customers')
            .then((customers) => {
                if (active) setMasterCustomers(customers);
            })
            .catch((error) => {
                if (active) {
                    setNotice({
                        bad: true,
                        text: `Daftar customer gagal dimuat: ${error.message}`,
                    });
                }
            });

        return () => { active = false; };
    }, [canEdit]);

    useEffect(() => {
        if (selectedDate) {
            setFobForm((current) => ({ ...current, date: selectedDate }));
        }
    }, [selectedDate]);

    useEffect(() => {
        refreshDashboardRef.current = refreshDashboard;
    }, [refreshDashboard]);

    useEffect(() => {
        if (forecastFobEdit) {
            document.querySelector('.forecast-fob-edit-panel')?.scrollIntoView({
                behavior: 'smooth',
                block: 'center',
            });
        }
    }, [forecastFobEdit?.customer_key, forecastFobEdit?.date]);

    useEffect(() => {
        if (fobDeleteTarget) {
            document.querySelector('.fob-delete-confirmation')?.scrollIntoView({
                behavior: 'smooth',
                block: 'nearest',
            });
        }
    }, [fobDeleteTarget]);

    useEffect(() => {
        if (!canSyncDailySales) return undefined;

        let active = true;
        let syncInFlight = false;
        const syncEmail = async () => {
            if (
                !active ||
                syncInFlight ||
                document.visibilityState === 'hidden'
            ) {
                return;
            }

            syncInFlight = true;
            setEmailSyncStatus({
                loading: true,
                text: 'Memeriksa email Daily Report Planner...',
            });
            try {
                const result = await api('/api/email/daily-sales/sync', {
                    method: 'POST',
                    signal: AbortSignal.timeout(90_000),
                });
                if (!active) return;
                const importedDetails = (result.imported ?? [])
                    .map((item) => `${item.report_date}: ${item.rows_saved} baris`)
                    .join('; ');
                const importedReportDates = (result.imported ?? [])
                    .map((item) => item.report_date)
                    .filter((reportDate) => typeof reportDate === 'string')
                    .sort();
                const latestImportedDate =
                    importedReportDates[importedReportDates.length - 1];
                const failedEmails = result.failed ?? [];
                const failedDetails = failedEmails
                    .map((item) => item.message)
                    .join(' ');
                const allEmailsFailed = failedEmails.length > 0
                    && (result.imported ?? []).length === 0;
                setEmailSyncStatus({
                    bad: failedEmails.length > 0,
                    text: [
                        allEmailsFailed
                            ? 'Email Planner ditemukan, tetapi impor gagal.'
                            : result.message,
                        importedDetails,
                        failedDetails,
                    ]
                        .filter(Boolean)
                        .join(' '),
                });
                if ((result.imported ?? []).length > 0) {
                    refreshDashboardRef.current(latestImportedDate).catch((error) => {
                        if (active) {
                            setEmailSyncStatus((current) => ({
                                ...current,
                                bad: true,
                                text: `${current?.text ?? ''} Data sudah diimpor, tetapi tampilan gagal diperbarui: ${error.message}`,
                            }));
                        }
                    });
                }
            } catch (error) {
                if (active) {
                    setEmailSyncStatus({
                        bad: true,
                        text: error.message || 'Sinkronisasi email Planner gagal.',
                    });
                }
            } finally {
                syncInFlight = false;
            }
        };

        const handleVisibilityChange = () => {
            if (document.visibilityState !== 'hidden') syncEmail();
        };
        document.addEventListener('visibilitychange', handleVisibilityChange);
        syncEmail();
        const timer = window.setInterval(syncEmail, EMAIL_SYNC_INTERVAL_MS);

        return () => {
            active = false;
            document.removeEventListener('visibilitychange', handleVisibilityChange);
            window.clearInterval(timer);
        };
    }, [canSyncDailySales]);

    useEffect(() => {
        const reportDate = dashboard?.report_date;
        if (!reportDate) {
            setMonthlySummary(null);
            setSummaryError('');
            setSummaryLoading(false);
            return undefined;
        }

        let active = true;
        setSummaryLoading(true);
        setSummaryError('');
        setMonthlySummary(null);

        api(`/api/home-summary?month=${encodeURIComponent(reportDate.slice(0, 7))}&through_date=${encodeURIComponent(reportDate)}`)
            .then((summary) => {
                if (active) setMonthlySummary(summary.month_summary);
            })
            .catch((error) => {
                if (active) setSummaryError(error.message || 'Ringkasan bulanan gagal dimuat.');
            })
            .finally(() => {
                if (active) setSummaryLoading(false);
            });

        return () => { active = false; };
    }, [dashboard]);

    useEffect(() => {
        if (!isDateRange) {
            setPeriodRows([]);
            setPeriodSalesOrderUnmapped([]);
            setPeriodError('');
            setPeriodLoading(false);
            return undefined;
        }

        let active = true;
        setPeriodLoading(true);
        setPeriodError('');

        const query = new URLSearchParams({
            start_date: rangeStartDate,
            end_date: rangeEndDate,
        });
        api(`/api/monthly-range?${query.toString()}`)
            .then((result) => {
                if (active) {
                    setPeriodRows(result.items || []);
                    setPeriodSalesOrderUnmapped(result.sales_order_unmapped || []);
                }
            })
            .catch((error) => {
                if (active) {
                    setPeriodError(error.message || 'Data periode gagal dimuat.');
                    setPeriodSalesOrderUnmapped([]);
                }
            })
            .finally(() => {
                if (active) setPeriodLoading(false);
            });

        return () => { active = false; };
    }, [isDateRange, rangeStartDate, rangeEndDate, forecastRefreshKey]);

    const periodDashboard = useMemo(() => {
        if (!isDateRange || periodLoading || periodError) return null;

        const customers = new Map();
        for (const item of periodRows) {
            const customerName = String(item.customer ?? '');
            const isFobCustomer = Boolean(item.is_fob_customer)
                || String(item.customer_key).startsWith('manualfob-')
                || customerName.toLocaleUpperCase('id-ID').includes('FOB');
            const customerKey = isFobCustomer
                ? customerName.trim().replace(/\s+/g, ' ').toLocaleLowerCase('id-ID')
                : item.customer_key;
            const key = `${item.operator}:${customerKey}`;
            const customer = customers.get(key) ?? {
                customer: customerName,
                customer_key: item.customer_key,
                operator: item.operator,
                so: 0,
                actual: 0,
                actual_is_forecast: false,
                manual_fob: String(item.customer_key).startsWith('manualfob-'),
                fob_customer: isFobCustomer,
            };
            customer.so += Number(item.so) || 0;
            customer.actual += Number(item.actual) || 0;
            customer.actual_is_forecast ||= Boolean(item.actual_is_forecast);
            customers.set(key, customer);
        }

        const operators = { SETU: [], KHT: [], BLORA: [], WUNUT: [], OFF: [] };
        let totalSo = 0;
        let totalActual = 0;
        for (const customer of customers.values()) {
            customer.diff = customer.actual - customer.so;
            totalSo += customer.so;
            totalActual += customer.actual;
            operators[customer.operator]?.push(customer);
        }

        return {
            operators,
            total_so: totalSo,
            total_actual: totalActual,
            diff: totalActual - totalSo,
            sales_order_unmapped: periodSalesOrderUnmapped,
        };
    }, [isDateRange, periodRows, periodLoading, periodError, periodSalesOrderUnmapped]);

    async function selectFile(selectedFile) {
        setFile(selectedFile);
        setCustomerMappings([]);
        setImportPreview(null);
        setNotice(null);
        if (!selectedFile) return;

        setPreviewBusy(true);
        const body = new FormData();
        body.append('file', selectedFile);
        try {
            const preview = await api('/api/import/preview', { method: 'POST', body });
            setImportPreview(preview);
            setCustomerMappings(preview.customers.map((item) => ({
                ...item,
                requiresMapping: !item.operator,
            })));
        } catch (error) {
            setImportPreview(null);
            setNotice({ bad: true, text: error.message });
        } finally {
            setPreviewBusy(false);
        }
    }

    async function importFile() {
        if (!file) {
            setNotice({ bad: true, text: 'Pilih file Excel terlebih dahulu.' });
            return;
        }
        if (previewBusy) {
            setNotice({ bad: true, text: 'Tunggu sampai pemeriksaan file selesai.' });
            return;
        }
        if (unmappedCount > 0) {
            setNotice({ bad: true, text: `Impor dibatalkan. Operator belum ditemukan otomatis untuk ${unmappedCount} customer. Periksa daftar customer yang belum terpetakan.` });
            return;
        }

        setBusy(true);
        setNotice(null);

        try {
            const newMappings = customerMappings
                .filter((item) => item.requiresMapping)
                .map(({ customer, operator }) => ({ customer, operator }));
            if (newMappings.length > 0) {
                await api('/api/customer-mapping/bulk', {
                    method: 'POST',
                    body: { mappings: newMappings },
                });
            }
            const body = new FormData();
            body.append('file', file);
            const result = await api('/api/import', { method: 'POST', body });
            setNotice({ bad: false, text: `${result.message} Baris terbaca: ${result.rows_read}; baris disimpan/diperbarui: ${result.rows_saved}.` });
            setFile(null);
            setCustomerMappings([]);
            setImportPreview(null);
            setFileInputKey((key) => key + 1);
            await refreshDashboard();
        } catch (error) {
            setNotice({ bad: true, text: error.message });
        } finally {
            setBusy(false);
        }
    }

    async function saveCustomerStatus(event) {
        event.preventDefault();
        if (!statusCustomerKey || !statusOperator) {
            setNotice({ bad: true, text: 'Pilih customer dan operator asalnya.' });
            return;
        }

        setStatusSaving(true);
        setNotice(null);
        try {
            const result = await api(
                `/api/customers/${encodeURIComponent(statusCustomerKey)}/status`,
                {
                    method: 'PUT',
                    body: {
                        operator: statusOperator,
                        off_from_date: offFromDate || null,
                    },
                },
            );
            setMasterCustomers((current) => current.map((customer) => (
                customer.customer_key === result.customer_key
                    ? {
                        ...customer,
                        operator: result.operator,
                        off_from_date: result.off_from_date,
                    }
                    : customer
            )));
            setNotice({
                bad: false,
                text: `${selectedStatusCustomer?.customer_name ?? 'Customer'} berhasil diperbarui.`,
            });

            try {
                await refreshForecast();
                await refreshDashboard(selectedDate);
            } catch (error) {
                setNotice({
                    bad: true,
                    text: `Status tersimpan, tetapi Harian gagal diperbarui: ${error.message}`,
                });
            }
        } catch (error) {
            setNotice({ bad: true, text: error.message || 'Status customer gagal disimpan.' });
        } finally {
            setStatusSaving(false);
        }
    }

    async function saveForecastCustomerMappings() {
        const mappings = unmappedSalesOrderCustomers.map((customer) => ({
            customer,
            operator: forecastCustomerMappings[customer] ?? '',
            region_operator: forecastCustomerRegionOperators[customer] ?? '',
        }));
        if (mappings.some((mapping) => (
            !mapping.operator || (mapping.operator === 'FOB' && !mapping.region_operator)
        ))) {
            setNotice({ bad: true, text: 'Pilih operator dan operator wilayah FOB untuk setiap customer baru sebelum menyimpan.' });
            return;
        }

        setForecastMappingBusy(true);
        setNotice(null);
        try {
            const result = await api('/api/customer-mapping/bulk', {
                method: 'POST',
                body: { mappings },
            });
            setForecastCustomerMappings({});
            setForecastCustomerRegionOperators({});

            try {
                await refreshForecast();
            } catch (error) {
                setNotice({
                    bad: true,
                    text: `${result.saved} pemetaan berhasil disimpan, tetapi data prognosis gagal diperbarui: ${error.message}`,
                });
                return;
            }

            setNotice({
                bad: false,
                text: `${result.saved} pemetaan customer berhasil disimpan dan digunakan untuk prognosis berikutnya.`,
            });
        } catch (error) {
            setNotice({ bad: true, text: error.message });
        } finally {
            setForecastMappingBusy(false);
        }
    }

    async function saveManualFob(event) {
        event.preventDefault();
        if (!fobForm.date) {
            setNotice({ bad: true, text: 'Pilih tanggal laporan untuk data FOB.' });
            return;
        }
        if (parsedSo == null || parsedActual == null) {
            setNotice({ bad: true, text: 'SO dan Actual harus berupa angka valid. Gunakan titik untuk ribuan dan koma untuk desimal, contoh: 15.000 atau 1.234,56.' });
            return;
        }
        if (parsedSo < 0 || parsedActual < 0) {
            setNotice({ bad: true, text: 'SO dan Actual tidak boleh bernilai negatif.' });
            return;
        }

        setFobSaving(true);
        setNotice(null);
        try {
            await api(editingFob ? `/api/manual-fob-sales/${editingFob.id}` : '/api/manual-fob-sales', {
                method: editingFob ? 'PUT' : 'POST',
                body: {
                    date: fobForm.date,
                    customer: fobForm.customer,
                    operator: fobForm.operator,
                    so: parsedSo,
                    actual: parsedActual,
                },
            });
            const savedDate = fobForm.date;
            setNotice({ bad: false, text: `Data customer FOB berhasil ${editingFob ? 'diperbarui' : 'disimpan'} untuk ${savedDate}.` });
            setEditingFob(null);
            setFobForm((current) => ({ ...current, customer: '', so: '', actual: '' }));
            try {
                await refreshDashboard(savedDate);
            } catch (error) {
                setNotice({ bad: true, text: `Data FOB tersimpan, tetapi dashboard gagal diperbarui: ${error.message}` });
            }
        } catch (error) {
            setNotice({ bad: true, text: error.message });
        } finally {
            setFobSaving(false);
        }
    }

    function editManualFob(row, operator) {
        setEditingFob({ id: row.manual_fob_id });
        setFobForm({
            date: dashboard?.report_date ?? selectedDate ?? '',
            customer: row.customer,
            operator,
            so: String(row.so ?? ''),
            actual: String(row.actual ?? ''),
        });
        document.querySelector('.manual-fob-panel')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    async function deleteManualFob(row) {
        if (!row.manual_fob_id) {
            setNotice({ bad: true, text: `ID data FOB "${row.customer}" tidak ditemukan. Muat ulang halaman sebelum mencoba lagi.` });
            return;
        }
        const reportDate = dashboard?.report_date ?? selectedDate;
        setFobDeleteTarget({
            type: 'manual',
            id: row.manual_fob_id,
            customer: row.customer,
            reportDate,
        });
    }

    function editForecastFob(row) {
        setForecastFobEdit({
            date: dashboard?.report_date ?? selectedDate ?? '',
            customer_key: row.customer_key,
            customer: row.customer,
            so: String(row.so ?? ''),
            actual: String(row.actual ?? ''),
        });
    }

    async function saveForecastFobEdit(event) {
        event.preventDefault();
        const so = parseIndonesianNumber(forecastFobEdit?.so ?? '');
        const actual = parseIndonesianNumber(forecastFobEdit?.actual ?? '');
        if (so == null || actual == null) {
            setNotice({ bad: true, text: 'SO dan Actual harus berupa angka valid.' });
            return;
        }

        setForecastFobSaving(true);
        setNotice(null);
        try {
            await api('/api/forecast-fob-override', {
                method: 'PUT',
                body: {
                    date: forecastFobEdit.date,
                    customer_key: forecastFobEdit.customer_key,
                    so,
                    actual,
                },
            });
            setForecastFobEdit(null);
            setNotice({ bad: false, text: `Prognosa FOB "${forecastFobEdit.customer}" berhasil diperbarui.` });
            await refreshDashboard(forecastFobEdit.date);
        } catch (error) {
            setNotice({ bad: true, text: error.message });
        } finally {
            setForecastFobSaving(false);
        }
    }

    async function deleteForecastFob(row) {
        const reportDate = dashboard?.report_date ?? selectedDate;
        if (!reportDate) {
            setNotice({ bad: true, text: 'Pilih tanggal sebelum menyembunyikan prognosa FOB.' });
            return;
        }

        setFobDeleteTarget({
            type: 'forecast',
            customerKey: row.customer_key,
            customer: row.customer,
            reportDate,
        });
    }

    async function confirmDeleteFob() {
        if (!fobDeleteTarget) return;
        const isManual = fobDeleteTarget.type === 'manual';
        const setSaving = isManual ? setFobSaving : setForecastFobSaving;
        setSaving(true);
        setNotice(null);
        try {
            if (isManual) {
                await api(`/api/manual-fob-sales/${fobDeleteTarget.id}`, { method: 'DELETE' });
            } else {
                const query = new URLSearchParams({
                    report_date: fobDeleteTarget.reportDate,
                    customer_key: fobDeleteTarget.customerKey,
                });
                await api(`/api/forecast-fob-override?${query.toString()}`, { method: 'DELETE' });
            }
            const successText = isManual
                ? `Data FOB "${fobDeleteTarget.customer}" berhasil dihapus.`
                : `Prognosa FOB "${fobDeleteTarget.customer}" disembunyikan untuk ${fobDeleteTarget.reportDate}.`;
            const refreshDate = fobDeleteTarget.reportDate;
            setFobDeleteTarget(null);
            setNotice({ bad: false, text: successText });
            try {
                await refreshDashboard(isManual ? undefined : refreshDate);
            } catch (error) {
                setNotice({
                    bad: true,
                    text: `${successText} Tabel gagal dimuat ulang: ${error.message}`,
                });
            }
        } catch (error) {
            setNotice({ bad: true, text: error.message });
        } finally {
            setSaving(false);
        }
    }

    function cancelFobEdit() {
        setEditingFob(null);
        setFobForm((current) => ({
            date: dashboard?.report_date ?? selectedDate ?? '',
            customer: '',
            operator: 'SETU',
            so: '',
            actual: '',
        }));
    }

    const formatDateRange = (startDate, endDate) =>
        `${startDate?.split('-').reverse().join('/') ?? ''} - ${endDate?.split('-').reverse().join('/') ?? ''}`;
    const singleDateForFob = selectedDate || dashboard?.report_date || rangeEndDate || rangeStartDate;
    function showSelectedDateForFob() {
        if (!singleDateForFob) return;
        setRangeStartDate(singleDateForFob);
        setRangeEndDate(singleDateForFob);
    }
    const displayedDashboard = isDateRange ? periodDashboard : dashboard;
    const unmappedSalesOrderCustomers = displayedDashboard?.sales_order_unmapped ?? [];
    const exportMonth = (selectedDate || dashboard?.report_date || '').slice(0, 7);

    async function exportMonthlyReport() {
        const reportMonth = exportMonth;
        if (!reportMonth) {
            setNotice({ bad: true, text: 'Tanggal laporan belum tersedia untuk membuat export.' });
            return;
        }

        const [year, month] = reportMonth.split('-');
        setExportLoading(true);
        setNotice(null);
        try {
            const response = await fetch(`/api/monthly/export?year=${year}&month=${month}`, {
                credentials: 'same-origin',
            });
            if (!response.ok) {
                const payload = await response.json().catch(() => ({}));
                throw new Error(payload.detail || 'Export Excel bulanan gagal dibuat.');
            }

            const workbook = await response.blob();
            const url = URL.createObjectURL(workbook);
            const link = document.createElement('a');
            link.href = url;
            link.download = `Rekap_Bulanan_${reportMonth}.xlsx`;
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) {
            setNotice({ bad: true, text: error.message || 'Export Excel bulanan gagal dibuat.' });
        } finally {
            setExportLoading(false);
        }
    }

    return (
        <>
            {emailSyncStatus && (
                <div className={`notice${emailSyncStatus.bad ? ' bad' : ''}`} role="status">
                    {emailSyncStatus.text}
                </div>
            )}
            {isDateRange && periodLoading && (
                <div className="notice" role="status">Memuat data periode...</div>
            )}
            {isDateRange && periodError && (
                <div className="notice bad" role="alert">{periodError}</div>
            )}
            {unmappedSalesOrderCustomers.length > 0 && (
                canEdit ? (
                    <section className="mapping-panel">
                        <div className="mapping-panel-heading">
                            <b>Pemetaan Customer Prognosa</b>
                            <span>{unmappedSalesOrderCustomers.length} customer baru</span>
                        </div>
                        <p className="mapping-complete">
                            Pilih operator untuk customer dari spreadsheet. Untuk customer FOB, pilih juga operator wilayah. Pemetaan disimpan ke master dan berlaku untuk prognosis berikutnya.
                        </p>
                        <div className="mapping-table-wrap"><table className="mapping-table">
                            <thead><tr><th>Customer Baru</th><th>Operator / Kategori</th><th>Operator Wilayah FOB</th></tr></thead>
                            <tbody>{unmappedSalesOrderCustomers.map((customer) => (
                                <tr key={customer}>
                                    <td>{customer}</td>
                                    <td><select
                                        aria-label={`Operator untuk ${customer}`}
                                        value={forecastCustomerMappings[customer] ?? ''}
                                        onChange={(event) => setForecastCustomerMappings((current) => ({
                                            ...current,
                                            [customer]: event.target.value,
                                        }))}
                                    >
                                        <option value="">Pilih operator</option>
                                        <option value="SETU">SETU</option>
                                        <option value="KHT">KHT</option>
                                        <option value="BLORA">BLORA</option>
                                        <option value="WUNUT">WUNUT</option>
                                        <option value="FOB">FOB</option>
                                        <option value="OFF">OFF (Customer nonaktif)</option>
                                    </select></td>
                                    <td>{forecastCustomerMappings[customer] === 'FOB' && (
                                        <select
                                            aria-label={`Operator wilayah FOB untuk ${customer}`}
                                            value={forecastCustomerRegionOperators[customer] ?? ''}
                                            onChange={(event) => setForecastCustomerRegionOperators((current) => ({
                                                ...current,
                                                [customer]: event.target.value,
                                            }))}
                                        >
                                            <option value="">Pilih operator wilayah</option>
                                            <option value="SETU">SETU</option>
                                            <option value="KHT">KHT</option>
                                            <option value="BLORA">BLORA</option>
                                            <option value="WUNUT">WUNUT</option>
                                        </select>
                                    )}</td>
                                </tr>
                            ))}</tbody>
                        </table></div>
                        <button
                            className="primary"
                            type="button"
                            onClick={saveForecastCustomerMappings}
                            disabled={forecastMappingBusy || unmappedSalesOrderCustomers.some(
                                (customer) => (
                                    !forecastCustomerMappings[customer]
                                    || (forecastCustomerMappings[customer] === 'FOB'
                                        && !forecastCustomerRegionOperators[customer])
                                ),
                            )}
                        >
                            {forecastMappingBusy ? 'Menyimpan...' : 'Simpan Pemetaan Customer'}
                        </button>
                    </section>
                ) : (
                    <div className="notice bad" role="alert">
                        Customer berikut dari sheet SO belum cocok dengan master customer:
                        {' '}{unmappedSalesOrderCustomers.join(', ')}. Hubungi admin untuk menyimpan pemetaan.
                    </div>
                )
            )}
            <section className="monthly-export-panel">
                <span>Export seluruh data bulan {exportMonth || '—'} sesuai template Excel.</span>
                <button
                    className="primary"
                    type="button"
                    onClick={exportMonthlyReport}
                    disabled={exportLoading || !exportMonth}
                >
                    {exportLoading ? 'Menyiapkan Excel...' : 'Export Excel Bulanan'}
                </button>
            </section>
            {canEdit && isDateRange && singleDateForFob && (
                <div className="notice" role="status">
                    Edit/hapus FOB tersedia untuk satu tanggal. Pilih tanggal {singleDateForFob.split('-').reverse().join('/')}:
                    {' '}
                    <button className="primary" type="button" onClick={showSelectedDateForFob}>
                        Tampilkan tanggal tunggal
                    </button>
                </div>
            )}
            {fobDeleteTarget && (
                <div className="notice fob-delete-confirmation" role="group" aria-label="Konfirmasi aksi FOB">
                    <span>
                        {fobDeleteTarget.type === 'manual'
                            ? `Hapus data FOB "${fobDeleteTarget.customer}" pada tanggal ${fobDeleteTarget.reportDate}?`
                            : `Sembunyikan prognosa FOB "${fobDeleteTarget.customer}" pada tanggal ${fobDeleteTarget.reportDate}?`}
                    </span>
                    <div className="fob-delete-confirmation-actions">
                        <button
                            type="button"
                            onClick={() => setFobDeleteTarget(null)}
                            disabled={fobDeleteTarget.type === 'manual' ? fobSaving : forecastFobSaving}
                        >
                            Batal
                        </button>
                        <button
                            className="primary"
                            type="button"
                            onClick={confirmDeleteFob}
                            disabled={fobDeleteTarget.type === 'manual' ? fobSaving : forecastFobSaving}
                        >
                            {fobDeleteTarget.type === 'manual' ? 'Hapus FOB' : 'Sembunyikan prognosa'}
                        </button>
                    </div>
                </div>
            )}
            <OperatorTables
                data={displayedDashboard?.operators ?? {}}
                dailySummary={displayedDashboard}
                dailySummaryTitle={isDateRange
                    ? `Penyerapan Periode ${formatDateRange(rangeStartDate, rangeEndDate)}`
                    : undefined}
                monthlySummary={monthlySummary}
                summaryMonth={dashboard?.report_date?.slice(0, 7)}
                summaryError={summaryError}
                summaryLoading={summaryLoading}
                onEditManualFob={canEdit && !isDateRange ? editManualFob : undefined}
                onDeleteManualFob={canEdit && !isDateRange ? deleteManualFob : undefined}
                onEditForecastFob={canEdit && !isDateRange ? editForecastFob : undefined}
                onDeleteForecastFob={canEdit && !isDateRange ? deleteForecastFob : undefined}
            />
            {canEdit && <>
            <form className="manual-fob-panel" onSubmit={saveCustomerStatus}>
                <div className="manual-fob-heading">
                    <b>Atur Status Customer</b>
                    <small>Data sebelum tanggal OFF tetap memakai operator asal; prognosis SO berhenti sejak tanggal OFF.</small>
                </div>
                <div className="manual-fob-fields">
                    <label><span>Customer</span><select
                        required
                        value={statusCustomerKey}
                        onChange={(event) => {
                            const customer = masterCustomers.find(
                                (item) => item.customer_key === event.target.value,
                            );
                            setStatusCustomerKey(event.target.value);
                            setStatusOperator(
                                ['SETU', 'KHT', 'BLORA', 'WUNUT'].includes(customer?.operator)
                                    ? customer.operator
                                    : '',
                            );
                            setOffFromDate(customer?.off_from_date?.slice(0, 10) ?? '');
                        }}
                    >
                        <option value="">Pilih customer</option>
                        {masterCustomers.map((customer) => (
                            <option key={customer.customer_key} value={customer.customer_key}>
                                {customer.customer_name} ({customer.off_from_date
                                    ? `${customer.operator} → OFF sejak ${customer.off_from_date}`
                                    : customer.operator})
                            </option>
                        ))}
                    </select></label>
                    <label><span>Operator Asal</span><select
                        required
                        value={statusOperator}
                        onChange={(event) => setStatusOperator(event.target.value)}
                    >
                        <option value="">Pilih operator</option>
                        <option value="SETU">SETU</option>
                        <option value="KHT">KHT</option>
                        <option value="BLORA">BLORA</option>
                        <option value="WUNUT">WUNUT</option>
                    </select></label>
                    <label><span>OFF Mulai Tanggal</span><input
                        type="date"
                        value={offFromDate}
                        onChange={(event) => setOffFromDate(event.target.value)}
                    /></label>
                    <div className="manual-fob-actions">
                        <button className="primary" type="submit" disabled={statusSaving}>
                            {statusSaving ? 'Menyimpan...' : 'Simpan Status'}
                        </button>
                    </div>
                </div>
            </form>
            <form className="manual-fob-panel" onSubmit={saveManualFob}>
                <div className="manual-fob-heading">
                    <b>{editingFob ? 'Edit Customer FOB' : 'Input Manual Customer FOB'}</b>
                    <small>Isi hanya pada tanggal di bulan yang memiliki customer FOB.</small>
                </div>
                <div className="manual-fob-fields">
                    <label><span>Tanggal Laporan</span><input required type="date" value={fobForm.date} onChange={(event) => setFobForm((current) => ({ ...current, date: event.target.value }))} /></label>
                    <label><span>Nama FOB Customer</span><input required maxLength="150" value={fobForm.customer} onChange={(event) => setFobForm((current) => ({ ...current, customer: event.target.value }))} /></label>
                    <label><span>Pilihan MS</span><select value={fobForm.operator} onChange={(event) => setFobForm((current) => ({ ...current, operator: event.target.value }))}>
                        <option value="SETU">SETU</option><option value="KHT">KHT</option><option value="BLORA">BLORA</option><option value="WUNUT">WUNUT</option>
                    </select></label>
                    <label><span>SO</span><input required type="text" inputMode="decimal" placeholder="Contoh: 15.000" value={fobForm.so} onChange={(event) => setFobForm((current) => ({ ...current, so: event.target.value }))} /></label>
                    <label><span>Actual</span><input required type="text" inputMode="decimal" placeholder="Contoh: 2.065" value={fobForm.actual} onChange={(event) => setFobForm((current) => ({ ...current, actual: event.target.value }))} /></label>
                    <label><span>Diff (Actual − SO)</span><input className={fobDiff < 0 ? 'diff-neg' : 'diff-pos'} readOnly value={formatFobNumber(fobDiff)} /></label>
                    <div className="manual-fob-actions">
                        {editingFob && <button className="secondary" type="button" onClick={cancelFobEdit} disabled={fobSaving}>Batal</button>}
                        <button className="primary" type="submit" disabled={fobSaving}>{fobSaving ? 'Menyimpan...' : editingFob ? 'Simpan Perubahan' : 'Simpan FOB'}</button>
                    </div>
                </div>
            </form>
            {forecastFobEdit && <form
                className="manual-fob-panel forecast-fob-edit-panel"
                onSubmit={saveForecastFobEdit}
            >
                <div className="manual-fob-heading">
                    <b>Edit Prognosa FOB</b>
                    <small>Perubahan hanya berlaku untuk tanggal laporan ini dan tidak mengubah spreadsheet.</small>
                </div>
                <div className="manual-fob-fields">
                    <label><span>Tanggal Laporan</span><input readOnly value={forecastFobEdit.date} /></label>
                    <label><span>Nama FOB Customer</span><input readOnly value={forecastFobEdit.customer} /></label>
                    <label><span>SO</span><input
                        required
                        type="text"
                        inputMode="decimal"
                        value={forecastFobEdit.so}
                        onChange={(event) => setForecastFobEdit((current) => ({
                            ...current,
                            so: event.target.value,
                        }))}
                    /></label>
                    <label><span>Actual</span><input
                        required
                        type="text"
                        inputMode="decimal"
                        value={forecastFobEdit.actual}
                        onChange={(event) => setForecastFobEdit((current) => ({
                            ...current,
                            actual: event.target.value,
                        }))}
                    /></label>
                    <label><span>Diff (Actual − SO)</span><input
                        className={(parseIndonesianNumber(forecastFobEdit.actual) ?? 0)
                            - (parseIndonesianNumber(forecastFobEdit.so) ?? 0) < 0 ? 'diff-neg' : 'diff-pos'}
                        readOnly
                        value={formatFobNumber(
                            (parseIndonesianNumber(forecastFobEdit.actual) ?? 0)
                            - (parseIndonesianNumber(forecastFobEdit.so) ?? 0),
                        )}
                    /></label>
                    <div className="manual-fob-actions">
                        <button
                            className="secondary"
                            type="button"
                            onClick={() => setForecastFobEdit(null)}
                            disabled={forecastFobSaving}
                        >
                            Batal
                        </button>
                        <button className="primary" type="submit" disabled={forecastFobSaving}>
                            {forecastFobSaving ? 'Menyimpan...' : 'Simpan Perubahan'}
                        </button>
                    </div>
                </div>
            </form>}
            <section className="import-panel" id="import-data">
                <label className="dropzone" htmlFor="excelFile">
                    <span className="cloud">☁↑</span><b>Klik untuk memilih file Excel</b><small>Format: .xlsx, .xlsm · Maks. 30 MB</small>
                    <input key={fileInputKey} id="excelFile" type="file" accept=".xlsx,.xlsm" onChange={(event) => selectFile(event.target.files?.[0] ?? null)} />
                </label>
                <div className="file-name">{file?.name ?? 'Belum ada file dipilih'}</div>
                <button className="primary import-btn" type="button" disabled={busy || previewBusy || unmappedCount > 0} onClick={importFile}>{previewBusy ? 'Memeriksa...' : busy ? 'Mengimpor...' : unmappedCount > 0 ? 'Operator Belum Dikenali' : '⟳  IMPOR / UPDATE SALES'}</button>
            </section>
            {customerMappings.length > 0 && <section className="mapping-panel">
                <div className="mapping-panel-heading">
                    <b>Pemetaan Customer</b>
                    <span>{autoMappedCount} otomatis · {manualMappedCount} manual · {unmappedCount} belum dipetakan</span>
                </div>
                {importPreview && <p className="mapping-complete">
                    Format {importPreview.import_format}; {importPreview.rows_read} baris data
                    {importPreview.start_date && importPreview.end_date
                        ? ` · ${importPreview.start_date} s.d. ${importPreview.end_date}`
                        : ''}
                </p>}
                {importPreview?.operator_conflicts?.length > 0 && <p className="mapping-complete">
                    Peringatan: operator di sheet berbeda dari master sistem untuk{' '}
                    {importPreview.operator_conflicts.map((item) =>
                        `${item.customer} (${item.source_operator} → ${item.system_operator})`,
                    ).join(', ')}. Impor mengikuti operator master sistem.
                </p>}
                {unmappedCount > 0 ? (
                    <>
                        <p className="mapping-complete">Pilih operator atau tandai OFF untuk customer yang tidak aktif. Pemetaan akan disimpan untuk impor berikutnya.</p>
                        <div className="mapping-table-wrap"><table className="mapping-table">
                            <thead><tr><th>Customer Baru</th><th>Operator</th></tr></thead>
                            <tbody>{customerMappings.filter((item) => !item.operator).map((item) => (
                                <tr key={item.customer}>
                                    <td>{item.customer}</td>
                                    <td><select aria-label={`Operator untuk ${item.customer}`} value={item.operator} onChange={(event) => setCustomerMappings((current) => current.map((entry) => entry.customer === item.customer ? { ...entry, operator: event.target.value } : entry))}>
                                        <option value="">Pilih operator</option>
                                        <option value="SETU">SETU</option>
                                        <option value="KHT">KHT</option>
                                        <option value="BLORA">BLORA</option>
                                        <option value="WUNUT">WUNUT</option>
                                        <option value="OFF">OFF (Customer nonaktif)</option>
                                    </select></td>
                                </tr>
                            ))}</tbody>
                        </table></div>
                    </>
                ) : (
                    <p className="mapping-complete">Semua customer sudah memiliki pemetaan. File siap diimpor.</p>
                )}
            </section>}
            </>}
            {notice && <div className={`notice${notice.bad ? ' bad' : ''}`} role="status">{notice.text}</div>}
        </>
    );
}