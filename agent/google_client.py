"""
Google Docs and Sheets read/write client.
Authenticates via service account JSON key.
"""
import os
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/spreadsheets",
]


def _credentials():
    key_path = os.environ["GOOGLE_SERVICE_ACCOUNT_KEY"]
    return service_account.Credentials.from_service_account_file(key_path, scopes=SCOPES)


def read_doc(doc_id: str) -> str:
    """Return the full plain-text content of a Google Doc."""
    service = build("docs", "v1", credentials=_credentials())
    doc = service.documents().get(documentId=doc_id).execute()
    return _extract_text(doc.get("body", {}).get("content", []))


def _extract_text(content: list) -> str:
    lines = []
    for block in content:
        paragraph = block.get("paragraph")
        if not paragraph:
            continue
        for el in paragraph.get("elements", []):
            text = el.get("textRun", {}).get("content", "")
            lines.append(text)
    return "".join(lines)


def read_sheet(sheet_id: str, range_: str = "A1:Z1000", sheet_name: str = None) -> list[list]:
    """Return sheet data as a list of rows (list of lists)."""
    service = build("sheets", "v4", credentials=_credentials())
    qualified_range = f"{sheet_name}!{range_}" if sheet_name else range_
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=sheet_id, range=qualified_range)
        .execute()
    )
    return result.get("values", [])


def append_to_doc(doc_id: str, text: str) -> None:
    """Append text (with a horizontal rule separator) to a Google Doc."""
    service = build("docs", "v1", credentials=_credentials())
    # Get current end index
    doc = service.documents().get(documentId=doc_id).execute()
    content = doc.get("body", {}).get("content", [])
    end_index = content[-1].get("endIndex", 1) - 1 if content else 1

    requests = [
        # Insert a newline + separator before the new entry
        {
            "insertText": {
                "location": {"index": end_index},
                "text": f"\n{'─' * 60}\n{text}\n",
            }
        }
    ]
    service.documents().batchUpdate(
        documentId=doc_id, body={"requests": requests}
    ).execute()


def append_to_sheet(sheet_id: str, rows: list[list], sheet_name: str = "Sheet1") -> None:
    """Append rows to a Google Sheet."""
    service = build("sheets", "v4", credentials=_credentials())
    service.spreadsheets().values().append(
        spreadsheetId=sheet_id,
        range=f"{sheet_name}!A1",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body={"values": rows},
    ).execute()


def write_sheet(sheet_id: str, range_: str, values: list[list], sheet_name: str = "Sheet1") -> None:
    """Write values to a specific range in a Google Sheet (overwrites existing)."""
    service = build("sheets", "v4", credentials=_credentials())
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=f"{sheet_name}!{range_}",
        valueInputOption="USER_ENTERED",
        body={"values": values},
    ).execute()


def clear_sheet(sheet_id: str, sheet_name: str = "Sheet1") -> None:
    """Clear all content from a sheet."""
    service = build("sheets", "v4", credentials=_credentials())
    service.spreadsheets().values().clear(
        spreadsheetId=sheet_id,
        range=f"{sheet_name}!A1:Z10000",
    ).execute()


def format_backlog_sheet(sheet_id: str, tasks: list[list], sheet_name: str = "Master Backlog") -> None:
    """Apply visual formatting to the Master Backlog sheet.

    - Header row: bold, dark navy background, white text, frozen
    - Body rows: colour-banded by workstream
    - Status column: green (Done), amber (In Progress), red (Deferred)
    - Column widths set for readability
    Column layout assumed: ID(0) Workstream(1) Epic(2) Task(3) Est_hrs(4) Value(5) VPH(6) Status(7) Need_By(8) Notes(9)
    """
    service = build("sheets", "v4", credentials=_credentials())
    spreadsheet = service.spreadsheets().get(spreadsheetId=sheet_id).execute()
    sheet_obj = next(
        (s for s in spreadsheet["sheets"] if s["properties"]["title"] == sheet_name), None
    )
    if not sheet_obj:
        raise ValueError(f"Sheet tab '{sheet_name}' not found.")
    gid = sheet_obj["properties"]["sheetId"]

    # Soft palette assigned in encounter order to each unique workstream
    WS_PALETTE = [
        {"red": 0.831, "green": 0.906, "blue": 0.996},  # sky blue
        {"red": 0.820, "green": 0.961, "blue": 0.851},  # mint green
        {"red": 0.918, "green": 0.863, "blue": 0.996},  # lavender
        {"red": 0.996, "green": 0.953, "blue": 0.784},  # pale yellow
        {"red": 0.988, "green": 0.878, "blue": 0.878},  # blush pink
        {"red": 0.831, "green": 0.965, "blue": 0.969},  # pale teal
    ]
    DEFAULT_COLOR = {"red": 0.957, "green": 0.957, "blue": 0.957}
    ws_color_map: dict[str, dict] = {}
    for t in tasks:
        ws = t[1] if len(t) > 1 else ""
        if ws and ws not in ws_color_map:
            ws_color_map[ws] = WS_PALETTE[len(ws_color_map) % len(WS_PALETTE)]

    STATUS_COLORS = {
        "Done":        {"red": 0.714, "green": 0.914, "blue": 0.718},  # green
        "In Progress": {"red": 1.000, "green": 0.929, "blue": 0.612},  # amber
        "Deferred":    {"red": 0.957, "green": 0.722, "blue": 0.722},  # red
    }

    requests = []

    # 1. Freeze header row
    requests.append({
        "updateSheetProperties": {
            "properties": {"sheetId": gid, "gridProperties": {"frozenRowCount": 1}},
            "fields": "gridProperties.frozenRowCount",
        }
    })

    # 2. Header: bold, dark navy, white text, centred
    requests.append({
        "repeatCell": {
            "range": {"sheetId": gid, "startRowIndex": 0, "endRowIndex": 1},
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": {"red": 0.196, "green": 0.278, "blue": 0.431},
                    "textFormat": {
                        "bold": True,
                        "fontSize": 10,
                        "foregroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                    },
                    "horizontalAlignment": "CENTER",
                    "verticalAlignment": "MIDDLE",
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)",
        }
    })

    # 3. Colour body rows by workstream
    for row_idx, task in enumerate(tasks):
        ws = task[1] if len(task) > 1 else ""
        color = ws_color_map.get(ws, DEFAULT_COLOR)
        r = row_idx + 1  # header is row 0
        requests.append({
            "repeatCell": {
                "range": {"sheetId": gid, "startRowIndex": r, "endRowIndex": r + 1},
                "cell": {"userEnteredFormat": {"backgroundColor": color}},
                "fields": "userEnteredFormat.backgroundColor",
            }
        })

    # 4. Colour-code Status cells (column 6)
    STATUS_COL = 7
    for row_idx, task in enumerate(tasks):
        status = task[STATUS_COL] if len(task) > STATUS_COL else ""
        cell_color = STATUS_COLORS.get(status)
        if cell_color:
            r = row_idx + 1
            requests.append({
                "repeatCell": {
                    "range": {
                        "sheetId": gid,
                        "startRowIndex": r, "endRowIndex": r + 1,
                        "startColumnIndex": STATUS_COL, "endColumnIndex": STATUS_COL + 1,
                    },
                    "cell": {"userEnteredFormat": {"backgroundColor": cell_color}},
                    "fields": "userEnteredFormat.backgroundColor",
                }
            })

    # 5. Column widths  (ID, WS, Epic, Task, Hrs, Value, VPH, Status, Need_By, Notes)
    COL_WIDTHS = [55, 155, 120, 270, 65, 55, 55, 95, 100, 220]
    for col_idx, width in enumerate(COL_WIDTHS):
        requests.append({
            "updateDimensionProperties": {
                "range": {
                    "sheetId": gid, "dimension": "COLUMNS",
                    "startIndex": col_idx, "endIndex": col_idx + 1,
                },
                "properties": {"pixelSize": width},
                "fields": "pixelSize",
            }
        })

    # 6. Wrap text for Task (3) and Notes (9) columns
    num_rows = len(tasks) + 1
    for col_idx in (3, 9):
        requests.append({
            "repeatCell": {
                "range": {
                    "sheetId": gid,
                    "startRowIndex": 1, "endRowIndex": num_rows,
                    "startColumnIndex": col_idx, "endColumnIndex": col_idx + 1,
                },
                "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP"}},
                "fields": "userEnteredFormat.wrapStrategy",
            }
        })

    # 7. Centre-align narrow columns: ID, Est_hrs, Value, VPH, Status, Need_By
    for col_idx in (0, 4, 5, 6, 7, 8):
        requests.append({
            "repeatCell": {
                "range": {
                    "sheetId": gid,
                    "startRowIndex": 1, "endRowIndex": num_rows,
                    "startColumnIndex": col_idx, "endColumnIndex": col_idx + 1,
                },
                "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER"}},
                "fields": "userEnteredFormat.horizontalAlignment",
            }
        })

    service.spreadsheets().batchUpdate(
        spreadsheetId=sheet_id, body={"requests": requests}
    ).execute()


def rename_sheet_tab(sheet_id: str, old_name: str, new_name: str) -> None:
    """Rename a sheet tab."""
    service = build("sheets", "v4", credentials=_credentials())
    spreadsheet = service.spreadsheets().get(spreadsheetId=sheet_id).execute()
    sheet_obj = next(
        (s for s in spreadsheet["sheets"] if s["properties"]["title"] == old_name), None
    )
    if not sheet_obj:
        raise ValueError(f"Sheet tab '{old_name}' not found.")
    sheet_gid = sheet_obj["properties"]["sheetId"]
    service.spreadsheets().batchUpdate(
        spreadsheetId=sheet_id,
        body={"requests": [{"updateSheetProperties": {
            "properties": {"sheetId": sheet_gid, "title": new_name},
            "fields": "title",
        }}]},
    ).execute()
