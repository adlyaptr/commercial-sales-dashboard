export const normalizeAveragePriceCustomer = (value) => (
    String(value ?? '').toLowerCase().replace(/[^a-z0-9]/g, '')
);

const customerOrderAliases = {
    ptciptalestariideanusa: 'CLIN',
    ptmitrakayagalvanize: 'MKG',
    ptoptimadhijaya: 'OPTIMA',
    adp: 'Alia Digital',
    ami: 'ATEJA',
    altksomasami: 'altinex /masami',
    calbeeksobmi: 'Calbee/ACE',
    cisfksorrs: 'cisf / rrs',
    dic: 'dic grapichs',
    gfranca: 'gf rancaekek',
    gfrsurcharge: 'GFR Surcharge',
    gfatom: 'GF ATOM',
    gfkulit: 'GF KULIT',
    hci: 'Honchuan',
    hli: 'HLI Green Power',
    idpksoaae: 'indoneptune /aae',
    hskksogas: 'hsk / gas',
    indofood: 'INDOFOOD NSF',
    ka: 'KARISMA',
    kgmksorrs: 'KGM / RRS',
    niagagaram: 'NIAGA GARAM',
    pcimengger: 'PCI MENGGER',
    pa: 'CV PA',
    spglobal: 'Surya Pamenang (Global)',
    spksojes: 'Surya Pamenang (JES)',
    greenpulse: 'GreenPulse',
    jiuqi: 'JIUQI',
    djarum: 'Djarum',
    kimiafarmaksoineko: 'Kimia Farma / IMA',
    ksn: 'KSN Maja',
    oaj: 'OPTIMA',
    fjiksosalmah: 'FJI / SBI',
    tongjiksogas: 'Tong Tji / GAS',
    winglokksoebm: 'winglok / ebm',
};

const januaryCustomerAliases = {
    adp: 'Alia Digital',
    calbeeksobmi: 'Calbee/ACE',
    fjiksosalmah: 'FJI / SBI',
    gfatom: 'GF ATOM',
    gfkulit: 'GF KULIT',
    gfranca: 'GF RANCAEKEK',
    gfrsurcharge: 'GFR Surcharge',
    hli: 'HLI Green Power',
    hskksogas: 'HSK / GAS',
    idpksoaae: 'INDONEPTUNE /AAE',
    indofood: 'INDOFOOD NSF',
    ka: 'KARISMA',
    kgmksorrs: 'KGM / RRS',
    niagagaram: 'NIAGA GARAM',
    pcimengger: 'PCI MENGGER',
    pa: 'CV PA',
    spglobal: 'Surya Pamenang (Global)',
    spksojes: 'Surya Pamenang (JES)',
    tongjiksogas: 'Tong Tji / GAS',
};

export function averagePriceCustomerName(customerKey, customerName, month) {
    const key = normalizeAveragePriceCustomer(customerKey);
    const alias = (month === '2026-01' && januaryCustomerAliases[key])
        || customerOrderAliases[key];
    return alias || customerName;
}

export function averagePriceCustomerIdentity(value, month) {
    const key = normalizeAveragePriceCustomer(value);
    const alias = (month === '2026-01' && januaryCustomerAliases[key])
        || customerOrderAliases[key];
    return normalizeAveragePriceCustomer(alias || value);
}

export const workbookCustomerGroups = [
    {
        label: 'Customer <50.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['CLIN', 'MKG', 'OPTIMA', 'SHB', 'GTL', 'TWK', 'BEM', 'TOMIMOTO', 'NIAGA GARAM', 'PCI MENGGER', 'Alia Digital'],
            'JAWA TENGAH': ['CV PA', 'GF KULIT', 'RPI', 'JARGAS', 'SDM'],
            'JAWA TIMUR': ['Djarum'],
        },
    },
    {
        label: 'Customer 50.001 - 100.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['BI Surcharge', 'BI', 'STM', 'SMA', 'IP', 'KARISMA', 'KTN', 'Honchuan'],
            'JAWA TENGAH': ['RB', 'GF ATOM'],
            'JAWA TIMUR': ['Surya Pamenang (Global)'],
        },
    },
    {
        label: 'Customer 100.001 - 200.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['NNI', 'GFR Surcharge', 'GF RANCAEKEK', 'BYC', 'HLI Green Power', 'Dic Grapichs', 'KSN Maja', 'ATEJA', 'ABC Kogen'],
            'JAWA TENGAH': [],
            'JAWA TIMUR': ['PLATINUM'],
        },
    },
    {
        label: 'Customer >200.001 Sm³/bln',
        regions: {
            'JAWA BARAT': ['UMI', 'Ceres', 'PCI 84 Surcharge', 'PCI 84', 'INDOFOOD NSF', 'Asahimas Surcharge', 'Asahimas'],
            'JAWA TENGAH': [],
        },
    },
    {
        label: 'KSO · Customer <50.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['FJI / SBI', 'ALTINEX /Masami', 'Winglok / EBM', 'PSD / WIRA', 'ABP / SBI', 'KGM / RRS', 'BDP / LEMB', 'Toyobo (KSO Ineko)', 'Citymall/Wira', 'SBI', 'KF'],
            'JAWA TENGAH': [],
        },
    },
    {
        label: 'KSO · Customer 50.001 - 100.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['CISF / RRS', 'PUJ - Lubricant', 'Tong Tji / GAS', 'Torabika HF', 'Torabika IC', 'SWS / ACE'],
            'JAWA TENGAH': [],
        },
    },
    {
        label: 'KSO · Customer 100.001 - 200.000 Sm³/bln',
        regions: {
            'JAWA BARAT': ['INDONEPTUNE /AAE', 'HSK / GAS', 'Surya Pamenang (Global)'],
            'JAWA TENGAH': ['HSK / GAS', 'Surya Pamenang (Global)'],
        },
    },
    {
        label: 'KSO · Customer >200.001 Sm³/bln',
        regions: {
            'JAWA BARAT': ['Torabika Cikupa/Ekajaya', 'Calbee/ACE', 'Surya Pamenang (JES)'],
            'JAWA TENGAH': ['Surya Pamenang (JES)'],
            'JAWA TIMUR': [],
        },
    },
];

export const laterWorkbookCustomerGroups = [
    { region: 'JAWA BARAT', customer: 'greenpulse', fromMonth: '2026-08', groupIndex: 0 },
    { region: 'JAWA BARAT', customer: 'ksnranca', fromMonth: '2026-06', groupIndex: 2 },
    { region: 'JAWA BARAT', customer: 'concord', fromMonth: '2026-09', groupIndex: 3 },
    { region: 'JAWA BARAT', customer: 'kimiafarmaima', fromMonth: '2026-09', groupIndex: 5 },
    { region: 'JAWA TENGAH', customer: 'jiuqi', fromMonth: '2026-04', groupIndex: 6 },
];

const workbookCustomerGroupByRegion = new Map();
const workbookRegionsByCustomer = new Map();
const januaryCentralEastCustomers = new Set(
    workbookCustomerGroups.flatMap((group) => [
        ...(group.regions['JAWA TENGAH'] || []),
        ...(group.regions['JAWA TIMUR'] || []),
    ]).map(normalizeAveragePriceCustomer),
);

workbookCustomerGroups.forEach((group, groupIndex) => {
    Object.entries(group.regions).forEach(([region, customers]) => {
        if (!workbookCustomerGroupByRegion.has(region)) {
            workbookCustomerGroupByRegion.set(region, new Map());
        }
        customers.forEach((customer) => {
            const customerKey = normalizeAveragePriceCustomer(customer);
            workbookCustomerGroupByRegion.get(region).set(customerKey, groupIndex);
            if (!workbookRegionsByCustomer.has(customerKey)) {
                workbookRegionsByCustomer.set(customerKey, new Set());
            }
            workbookRegionsByCustomer.get(customerKey).add(region);
        });
    });
});

export function averagePriceWorkbookGroupIndex(region, customer) {
    return workbookCustomerGroupByRegion
        .get(region)
        ?.get(normalizeAveragePriceCustomer(customer));
}

export function averagePriceWorkbookArea(region, customer, month) {
    const customerKey = normalizeAveragePriceCustomer(customer);
    if (month === '2026-01' && januaryCentralEastCustomers.has(customerKey)) {
        return 'JAWA TENGAH DAN TIMUR';
    }

    const laterCustomerGroup = laterWorkbookCustomerGroups.find((group) =>
        group.customer === customerKey && month >= group.fromMonth);
    const knownRegions = workbookRegionsByCustomer.get(customerKey);
    const normalizedRegion = laterCustomerGroup?.region
        || String(region ?? '').trim().toUpperCase()
        || (knownRegions?.size === 1 ? [...knownRegions][0] : '');

    if (
        month >= '2026-01'
        && month < '2026-08'
        && ['JAWA TENGAH', 'JAWA TIMUR', 'JAWA TENGAH DAN TIMUR'].includes(normalizedRegion)
    ) {
        return 'JAWA TENGAH DAN TIMUR';
    }
    return normalizedRegion || 'WILAYAH BELUM DIPETAKAN';
}

export function averagePriceRegionalPrognosis(rows, regionKey) {
    const regionRows = rows.filter((row) => (
        String(row.region || '').trim().toUpperCase().replace(/_/g, ' ').replace(/\s+/g, ' ') === regionKey
        && row.has_valid_price
        && Number(row.sm3) > 0
    ));
    const includedRows = regionRows.filter((row) => row.include_in_summary !== false);
    const calculationRows = includedRows.length > 0 ? includedRows : regionRows;
    const totals = calculationRows.reduce((result, row) => ({
        sm3: result.sm3 + Number(row.sm3),
        rupiah: result.rupiah + Number(row.rupiah),
    }), { sm3: 0, rupiah: 0 });

    return totals.sm3 > 0 ? totals.rupiah / totals.sm3 : null;
}
