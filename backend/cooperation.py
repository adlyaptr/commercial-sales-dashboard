import calendar
import csv
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO, StringIO
import re
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException


COOPERATION_FIELDS = (
    "code",
    "customer",
    "address",
    "mother_station",
    "forms_of_cooperation",
    "agreement_number",
    "volume_min_mmbtu",
    "volume_max_mmbtu",
    "volume_min_sm3",
    "volume_max_sm3",
    "volume_min_nm3",
    "volume_max_nm3",
    "price_usd_mmbtu",
    "price_usd_m3",
    "price_idr_m3",
    "kurs",
    "invoicing",
    "terms_of_payment",
    "contract_signed",
    "gas_in",
    "end_of_contract",
    "remarks",
    "pic_customer",
    "telephone",
)

INDONESIAN_MONTHS = {
    "januari": "January",
    "jan": "January",
    "februari": "February",
    "feb": "February",
    "maret": "March",
    "mar": "March",
    "mei": "May",
    "juni": "June",
    "jun": "June",
    "juli": "July",
    "jul": "July",
    "agustus": "August",
    "agu": "August",
    "ags": "August",
    "okt": "October",
    "oktober": "October",
    "nov": "November",
    "desember": "December",
    "des": "December",
}


def _cell_text(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, date):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, float):
        return format(value, ".15g")
    return str(value).strip()


def parse_contract_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None

    text = value.strip()
    for indonesian, english in sorted(
        INDONESIAN_MONTHS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        text = re.sub(
            rf"\b{indonesian}\b",
            english,
            text,
            flags=re.IGNORECASE,
        )

    for date_format in (
        "%Y-%m-%d",
        "%d-%b-%Y",
        "%d-%b-%y",
        "%d-%B-%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%d/%m/%Y",
        "%d/%m/%y",
    ):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    for date_format in ("%B %Y", "%b %Y"):
        try:
            month = datetime.strptime(text, date_format)
            last_day = calendar.monthrange(month.year, month.month)[1]
            return date(month.year, month.month, last_day)
        except ValueError:
            continue
    return None


COOPERATION_SHEET_COLUMNS = {
    "code": "code",
    "nama customer": "customer",
    "jenis": "jenis",
    "ms": "mother_station",
    "area": "area",
    "min volume (sm3)": "volume_min_sm3",
    "max volume (sm3)": "volume_max_sm3",
    "min volume (mmbtu)": "volume_min_mmbtu",
    "max volume (mmbtu)": "volume_max_mmbtu",
    "harga rp/m3": "price_idr_m3",
    "harga usd/mmbtu": "price_usd_mmbtu",
    "pjbg": "pjbg",
    "add/amd i": "add_amd_i",
    "add/amd ii": "add_amd_ii",
    "add/amd iii": "add_amd_iii",
    "add/amd iv": "add_amd_iv",
    "add/amd v": "add_amd_v",
    "add/amd vi": "add_amd_vi",
    "add/amd vii": "add_amd_vii",
    "masa berlaku": "masa_berlaku",
}


def parse_cooperation_csv(content):
    try:
        rows = list(csv.reader(StringIO(content.lstrip("\ufeff"))))
    except csv.Error as exc:
        raise ValueError("Data CSV Google Sheets tidak valid.") from exc
    if not rows:
        raise ValueError("Google Sheets tidak berisi header.")

    header_indexes = {
        " ".join(header.split()).casefold(): index
        for index, header in enumerate(rows[0])
    }
    missing_columns = [
        header for header in COOPERATION_SHEET_COLUMNS
        if header not in header_indexes
    ]
    if missing_columns:
        raise ValueError(
            "Kolom Google Sheets tidak lengkap: " + ", ".join(missing_columns)
        )

    records = []
    for row_number, row in enumerate(rows[1:], start=2):
        values = {
            field: row[header_indexes[header]].strip()
            if header_indexes[header] < len(row)
            else ""
            for header, field in COOPERATION_SHEET_COLUMNS.items()
        }
        if not values["code"] and not values["customer"]:
            continue

        end_contract_date = parse_contract_date(values["masa_berlaku"])
        if values["masa_berlaku"] and end_contract_date is None:
            raise ValueError(
                f"Tanggal Masa Berlaku pada baris {row_number} tidak dikenali: "
                f"{values['masa_berlaku']}"
            )

        values["id"] = row_number
        values["sort_order"] = row_number
        values["address"] = values["area"]
        values["forms_of_cooperation"] = values["jenis"]
        values["agreement_number"] = values["pjbg"]
        values["end_of_contract"] = values["masa_berlaku"]
        values["end_contract_date"] = end_contract_date
        records.append(values)

    if not records:
        raise ValueError("Tidak ada data customer pada Google Sheets.")
    return records


def _normalized_label(value):
    return " ".join(_cell_text(value).split()).casefold()


def is_expired_customer_summary_header(code, customer):
    return (
        _normalized_label(code) == "no"
        and _normalized_label(customer) == "nama customer"
    )


def is_expired_customer_summary_title(row):
    return any(
        "customer yang habis kontrak di" in _normalized_label(value)
        for value in row[:5]
    )


def parse_cooperation_workbook(content):
    try:
        workbook = load_workbook(
            BytesIO(content),
            data_only=True,
            read_only=True,
        )
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise ValueError("File Excel kerja sama tidak dapat dibaca.") from exc

    try:
        worksheet = next(
            (sheet for sheet in workbook.worksheets if sheet.title.strip().casefold() == "kontrak"),
            None,
        )
        if worksheet is None:
            raise ValueError("Sheet bernama 'kontrak' tidak ditemukan.")
        if worksheet.max_row > 5000 or worksheet.max_column > 30:
            raise ValueError("Ukuran sheet kontrak melebihi batas yang didukung.")

        records = []
        for row_number, row in enumerate(
            worksheet.iter_rows(min_row=8, max_col=25, values_only=True),
            start=8,
        ):
            if (
                is_expired_customer_summary_title(row)
                or is_expired_customer_summary_header(row[1], row[2])
            ):
                break
            if row[1] in (None, "") and row[2] in (None, ""):
                continue
            values = {
                field: _cell_text(row[column])
                for field, column in zip(COOPERATION_FIELDS, range(1, 25))
            }
            values["sort_order"] = row_number
            values["end_contract_date"] = parse_contract_date(row[21])
            records.append(values)
        if not records:
            raise ValueError("Tidak ada data customer pada sheet 'kontrak'.")
        return records
    finally:
        workbook.close()
