from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import SystemSetting

PRIMARY = colors.HexColor("#0F2942")
ACCENT = colors.HexColor("#0284C7")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")


def _company_header_info() -> dict[str, str]:
    return {
        "company_name": SystemSetting.get_value("company_name", "VoltGrid Power Utility"),
        "company_address": SystemSetting.get_value("company_address", "100 Energy Plaza, Metro City"),
        "company_phone": SystemSetting.get_value("company_phone", "+1 (555) 234-5678"),
        "company_email": SystemSetting.get_value("company_email", "billing@voltgrid.local"),
        "currency": SystemSetting.get_value("currency_symbol", "$"),
    }


def generate_invoice_pdf(bill) -> BytesIO:
    """Generate a clean printable PDF electricity invoice for a Bill."""
    info = _company_header_info()
    currency = info["currency"]
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=PRIMARY, spaceAfter=4
    )
    sub_style = ParagraphStyle(
        "SubStyle", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569")
    )
    section_style = ParagraphStyle(
        "SectionStyle", parent=styles["Heading3"], fontSize=11, textColor=PRIMARY, spaceBefore=10, spaceAfter=4
    )

    elements = [
        Paragraph(info["company_name"], title_style),
        Paragraph(
            f"{info['company_address']} | {info['company_phone']} | {info['company_email']}",
            sub_style,
        ),
        Spacer(1, 10),
        Paragraph(f"ELECTRICITY INVOICE: {bill.invoice_number}", section_style),
    ]

    meta_table = Table(
        [
            ["Customer Name:", bill.customer.full_name, "Invoice Number:", bill.invoice_number],
            ["Customer No:", bill.customer.customer_number, "Billing Period:", bill.period_label],
            ["Meter Number:", bill.meter.meter_number, "Billing Date:", bill.billing_date.strftime("%Y-%m-%d")],
            ["Phone:", bill.customer.phone, "Due Date:", bill.due_date.strftime("%Y-%m-%d")],
            ["Address:", bill.customer.address, "Status:", bill.status.upper()],
        ],
        colWidths=[32 * mm, 60 * mm, 32 * mm, 50 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 14))
    elements.append(Paragraph("Consumption & Charge Breakdown", section_style))

    charges_table = Table(
        [
            [
                "Tariff Plan",
                "Previous Reading",
                "Current Reading",
                "Units Consumed (kWh)",
                f"Rate ({currency}/kWh)",
                f"Total ({currency})",
            ],
            [
                bill.tariff_plan.name,
                f"{bill.previous_reading:,.2f}",
                f"{bill.current_reading:,.2f}",
                f"{bill.units_consumed:,.2f}",
                f"{bill.price_per_kwh:,.4f}",
                f"{currency}{bill.total_amount:,.2f}",
            ],
        ],
        colWidths=[36 * mm, 28 * mm, 28 * mm, 32 * mm, 25 * mm, 25 * mm],
    )
    charges_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 1), (-1, 1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(charges_table)
    elements.append(Spacer(1, 12))

    summary_table = Table(
        [
            ["Total Bill Amount:", f"{currency}{bill.total_amount:,.2f}"],
            ["Amount Paid:", f"{currency}{bill.amount_paid:,.2f}"],
            ["Balance Due:", f"{currency}{bill.balance_due:,.2f}"],
        ],
        colWidths=[45 * mm, 35 * mm],
        hAlign="RIGHT",
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("BACKGROUND", (0, 2), (-1, 2), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 16))
    elements.append(
        Paragraph(
            "Thank you for your prompt payment. Please quote the invoice number on all remittances.",
            sub_style,
        )
    )

    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_receipt_pdf(payment) -> BytesIO:
    """Generate a PDF payment receipt."""
    info = _company_header_info()
    currency = info["currency"]
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=PRIMARY, spaceAfter=4
    )
    sub_style = ParagraphStyle(
        "SubStyle", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569")
    )

    elements = [
        Paragraph(info["company_name"], title_style),
        Paragraph(
            f"{info['company_address']} | {info['company_phone']} | {info['company_email']}",
            sub_style,
        ),
        Spacer(1, 12),
        Paragraph(f"OFFICIAL PAYMENT RECEIPT — {payment.receipt_number}", styles["Heading2"]),
        Spacer(1, 8),
    ]

    rows = [
        ["Receipt Number:", payment.receipt_number],
        ["Payment Date:", payment.payment_date.strftime("%Y-%m-%d %H:%M UTC")],
        ["Customer:", f"{payment.customer.full_name} ({payment.customer.customer_number})"],
        ["Invoice Number:", payment.bill.invoice_number],
        ["Billing Period:", payment.bill.period_label],
        ["Payment Method:", payment.payment_method.name],
        ["Transaction Ref:", payment.transaction_reference or "N/A"],
        ["Payer Phone:", payment.payer_phone or "N/A"],
        ["Amount Paid:", f"{currency}{payment.amount:,.2f}"],
        ["Remaining Bill Balance:", f"{currency}{payment.bill.balance_due:,.2f}"],
        ["Bill Status:", payment.bill.status.upper()],
    ]
    table = Table(rows, colWidths=[55 * mm, 110 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BACKGROUND", (0, 8), (-1, 8), LIGHT_BG),
                ("FONTNAME", (0, 8), (-1, 8), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 18))
    elements.append(Paragraph("This receipt is system-generated and valid without signature.", sub_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_report_pdf(
    title: str,
    subtitle: str,
    columns: list[str],
    rows: list[list[str]],
    summary_items: list[tuple[str, str]] | None = None,
) -> BytesIO:
    """Generate a landscape tabular PDF report."""
    info = _company_header_info()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Heading1"], fontSize=16, textColor=PRIMARY, spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "ReportSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569")
    )

    elements = [
        Paragraph(f"{info['company_name']} — {title}", title_style),
        Paragraph(subtitle, sub_style),
        Spacer(1, 10),
    ]

    if summary_items:
        sum_rows = [[k, v] for k, v in summary_items]
        sum_table = Table(sum_rows, colWidths=[65 * mm, 60 * mm], hAlign="LEFT")
        sum_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(sum_table)
        elements.append(Spacer(1, 10))

    table_data = [columns] + (rows if rows else [["No records found"] + [""] * (len(columns) - 1)])
    avail_width = 268 * mm
    col_width = avail_width / max(len(columns), 1)
    data_table = Table(table_data, colWidths=[col_width] * len(columns), repeatRows=1)
    data_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(data_table)

    doc.build(elements)
    buffer.seek(0)
    return buffer
