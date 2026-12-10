import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import '../cooperation.css';

const contractColumns = [
    { key: 'customer', label: 'Nama Customer' },
    { key: 'volume_min_sm3', label: 'Min Volume (sm3)' },
    { key: 'volume_max_sm3', label: 'Max Volume (sm3)' },
    { key: 'masa_berlaku', label: 'Masa Berlaku' },
];

const contractFields = contractColumns.map(({ key }) => key);

const noWrapFields = new Set([
    'volume_min_sm3',
    'volume_max_sm3',
    'masa_berlaku',
]);

const statusFilters = [
    { key: 'all', label: 'Semua' },
    { key: 'active', label: 'Aktif' },
    { key: 'soon', label: 'Segera berakhir' },
    { key: 'ended', label: 'Berakhir' },
    { key: 'undated', label: 'Tanggal akhir kosong' },
];

function MetricCard({ label, value, caption, tone }) {
    return (
        <article className={`cooperation-metric ${tone || ''}`}>
            <span>{label}</span>
            <strong>{value}</strong>
            <small>{caption}</small>
        </article>
    );
}

function PageHeader({ eyebrow, title, description, children }) {
    return (
        <header className="cooperation-page-heading">
            <div>
                <p className="cooperation-eyebrow">{eyebrow}</p>
                <h1>{title}</h1>
                <p>{description}</p>
            </div>
            {children}
        </header>
    );
}

function getCounts(contracts) {
    return contracts.reduce((counts, contract) => {
        counts.all += 1;
        if (contract.status === 'undated') counts.undated += 1;
        if (contract.status === 'ended') counts.ended += 1;
        if (contract.status === 'active') {
            counts.active += 1;
            if (contract.days_remaining <= 90) counts.soon += 1;
        }
        return counts;
    }, { all: 0, active: 0, soon: 0, ended: 0, undated: 0 });
}

function getCustomerKey(contract) {
    const customer = String(contract.customer || '').trim();
    if (customer) return `customer:${customer.toLocaleLowerCase('id-ID')}`;

    const code = String(contract.code || '').trim();
    if (code) return `code:${code.toLocaleLowerCase('id-ID')}`;

    return `contract:${contract.id}`;
}

function getUniqueCustomerCounts(contracts) {
    return {
        all: new Set(contracts.map(getCustomerKey)).size,
        ended: new Set(
            contracts.filter((contract) => contract.status === 'ended').map(getCustomerKey),
        ).size,
    };
}

function CooperationList({ contracts, loading, error }) {
    const [activeFilter, setActiveFilter] = useState('all');
    const [search, setSearch] = useState('');
    const counts = useMemo(() => getCounts(contracts), [contracts]);
    const customerCounts = useMemo(() => getUniqueCustomerCounts(contracts), [contracts]);
    const rows = useMemo(() => {
        const query = search.trim().toLocaleLowerCase('id-ID');
        return contracts.filter((contract) => {
            const matchesText = !query || contractFields
                .some((field) => String(contract[field] || '').toLocaleLowerCase('id-ID').includes(query));
            const matchesStatus = activeFilter === 'all'
                || contract.status === activeFilter
                || (activeFilter === 'soon' && contract.status === 'active' && contract.days_remaining <= 90);
            return matchesText && matchesStatus;
        });
    }, [activeFilter, contracts, search]);

    return (
        <section className="cooperation-page">
            <div className="cooperation-heading-grid">
                <PageHeader
                    eyebrow="PEMANTAUAN KERJA SAMA"
                    title="Masa Berlaku"
                    description="Tanggal akhir berupa bulan dan tahun dihitung sampai hari terakhir bulan tersebut."
                />
                <PageHeader
                    eyebrow="KERJA SAMA CUSTOMER"
                    title="Daftar Kerja Sama"
                    description="Data disinkronkan otomatis dari Google Sheets Volume CNG 2026 setiap lima menit."
                />
            </div>

            {error && <div className="cooperation-error" role="alert">{error}</div>}
            <section className="cooperation-metrics" aria-label="Ringkasan kerja sama">
                <MetricCard label="TOTAL KONTRAK" value={customerCounts.all} caption="Customer unik" tone="blue" />
                <MetricCard label="AKTIF" value={counts.active} caption="Tanggal akhir belum lewat" tone="green" />
                <MetricCard label="SEGERA BERAKHIR" value={counts.soon} caption="Dalam 90 hari" tone="orange" />
                <MetricCard label="BERAKHIR" value={customerCounts.ended} caption="Customer unik dengan kontrak berakhir" tone="red" />
            </section>

            <div className="cooperation-content-grid">
                <ExpiryDetails contracts={contracts} loading={loading} />

                <section className="cooperation-panel cooperation-register">
                    <div className="cooperation-status-tabs" aria-label="Filter status kerja sama">
                        {statusFilters.map((filter) => (
                            <button
                                key={filter.key}
                                type="button"
                                className={activeFilter === filter.key ? 'active' : ''}
                                aria-pressed={activeFilter === filter.key}
                                onClick={() => setActiveFilter(filter.key)}
                            >
                                {filter.label} <span>{counts[filter.key]}</span>
                            </button>
                        ))}
                    </div>
                    <div className="cooperation-filters">
                        <label className="cooperation-search">
                            <span className="sr-only">Cari isi data kerja sama</span>
                            <input
                                value={search}
                                onChange={(event) => setSearch(event.target.value)}
                                placeholder="Cari nama customer..."
                            />
                        </label>
                    </div>
                    <div className="cooperation-table-scroll">
                        <table className="cooperation-table">
                            <thead>
                                <tr>
                                    {contractColumns.map((column) => (
                                        <th key={column.key}>{column.label}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {loading && <tr><td className="cooperation-empty" colSpan={contractFields.length}>Memuat data kerja sama...</td></tr>}
                                {!loading && rows.map((contract) => (
                                    <tr key={contract.id}>
                                        {contractFields.map((field) => {
                                            const value = contract[field] || '';
                                            return (
                                                <td key={field}>
                                                    <span
                                                        className={`cooperation-cell-text${noWrapFields.has(field) ? ' no-wrap' : ''}`}
                                                        title={value || undefined}
                                                    >
                                                        {value}
                                                    </span>
                                                </td>
                                            );
                                        })}
                                    </tr>
                                ))}
                                {!loading && rows.length === 0 && (
                                    <tr>
                                        <td className="cooperation-empty" colSpan={contractFields.length}>
                                            {contracts.length ? 'Tidak ada data yang sesuai dengan filter.' : 'Data belum tersedia dari spreadsheet kerja sama.'}
                                        </td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                    <div className="cooperation-table-foot">
                        <span>Menampilkan {rows.length} dari {contracts.length} kontrak</span>
                        <span>Tanggal akhir kosong: {counts.undated}</span>
                    </div>
                </section>
            </div>
        </section>
    );
}

function ExpiryDetails({ contracts, loading }) {
    const months = useMemo(() => {
        const now = new Date();
        return Array.from({ length: 6 }, (_, index) => {
            const month = new Date(now.getFullYear(), now.getMonth() + index, 1);
            const key = `${month.getFullYear()}-${String(month.getMonth() + 1).padStart(2, '0')}`;
            const monthContracts = contracts
                .filter((contract) => contract.end_contract_date?.slice(0, 7) === key)
                .sort((a, b) => a.end_contract_date.localeCompare(b.end_contract_date));
            return {
                key,
                label: new Intl.DateTimeFormat('id-ID', { month: 'short', year: 'numeric' }).format(month),
                detailLabel: new Intl.DateTimeFormat('id-ID', { month: 'long', year: 'numeric' }).format(month),
                contracts: monthContracts,
                value: monthContracts.length,
            };
        });
    }, [contracts]);
    const maxMonthCount = Math.max(1, ...months.map((month) => month.value));

    return (
        <section className="cooperation-expiry-section">
            {loading ? (
                <div className="cooperation-panel cooperation-dashboard-empty">Memuat data kerja sama...</div>
            ) : contracts.length === 0 ? (
                <div className="cooperation-panel cooperation-dashboard-empty">Data kerja sama belum tersedia dari spreadsheet.</div>
            ) : (
                <div className="cooperation-expiry-grid">
                    <section className="cooperation-panel cooperation-chart-panel">
                        <div className="cooperation-panel-heading">
                            <h2>Dokumen berakhir per bulan</h2>
                            <span>6 bulan ke depan</span>
                        </div>
                        <div className="cooperation-bars" role="img" aria-label="Jumlah kontrak yang berakhir dalam enam bulan ke depan">
                            {months.map((month) => (
                                <div className="cooperation-bar-column" key={month.key}>
                                    <strong>{month.value}</strong>
                                    <div className="cooperation-bar-track">
                                        <span style={{ height: `${month.value ? Math.max((month.value / maxMonthCount) * 92, 8) : 3}%` }} />
                                    </div>
                                    <small>{month.label}</small>
                                </div>
                            ))}
                        </div>
                    </section>
                    <section className="cooperation-panel cooperation-monthly-details">
                        <div className="cooperation-panel-heading">
                            <h2>Rincian dokumen berakhir per bulan</h2>
                            <span>Pilih bulan untuk melihat dokumennya</span>
                        </div>
                        <div className="cooperation-month-breakdown">
                            {months.map((month, index) => (
                                <details
                                    className="cooperation-month-detail"
                                    key={month.key}
                                    open={index === 0 && month.value > 0}
                                >
                                    <summary>
                                        <strong>{month.detailLabel}</strong>
                                        <span>{month.value} dokumen</span>
                                    </summary>
                                    {month.value ? (
                                        <div className="cooperation-attention-list">
                                            {month.contracts.map((contract) => (
                                                <article key={contract.id}>
                                                    <div>
                                                        <strong>{contract.customer || contract.code || 'Customer tidak tercatat'}</strong>
                                                    </div>
                                                    <span className="cooperation-month-contract-date">
                                                        {contract.masa_berlaku || contract.end_contract_date}
                                                    </span>
                                                </article>
                                            ))}
                                        </div>
                                    ) : (
                                        <p className="cooperation-month-empty">Tidak ada dokumen yang berakhir pada bulan ini.</p>
                                    )}
                                </details>
                            ))}
                        </div>
                    </section>
                </div>
            )}
        </section>
    );
}

export default function CooperationPage() {
    const [contracts, setContracts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    const refreshContracts = useCallback(async () => {
        setLoading(true);
        setError('');
        try {
            setContracts(await api('/api/cooperation/contracts'));
            return true;
        } catch (requestError) {
            setContracts([]);
            setError(requestError.message || 'Data kerja sama gagal dimuat.');
            return false;
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        refreshContracts();
        const interval = window.setInterval(refreshContracts, 5 * 60 * 1000);
        return () => window.clearInterval(interval);
    }, [refreshContracts]);

    return (
        <div className="cooperation-workspace">
            <CooperationList
                contracts={contracts}
                loading={loading}
                error={error}
            />
        </div>
    );
}
