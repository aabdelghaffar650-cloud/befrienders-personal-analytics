from pathlib import Path
import gspread
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
SCOPES=['https://www.googleapis.com/auth/spreadsheets.readonly']
ID='142kVlhI2IKp_iDnpAZ3v_A6XkxafOguS7BBqGwGUTd0'
ROOT=Path(__file__).resolve().parent

def google_rows(tab, *, cloud=False):
    if tab not in {'IDUs', 'IDUs_PILOT_WORKING'}:
        raise ValueError('Unsupported source tab')
    if cloud:
        from cloud_auth import sheet_credentials
        creds = sheet_credentials(ID, SCOPES)
        return gspread.authorize(creds).open_by_key(ID).worksheet(tab).get('A1:GX9376',value_render_option='UNFORMATTED_VALUE')

    token=ROOT/'private'/'token.json'; client=ROOT/'private'/'credentials.json'
    creds=Credentials.from_authorized_user_file(str(token),SCOPES) if token.exists() else None
    if creds and creds.expired and creds.refresh_token: creds.refresh(Request())
    if not creds or not creds.valid:
        if not client.exists(): raise FileNotFoundError('ضع Google OAuth Desktop credentials.json داخل private')
        creds=InstalledAppFlow.from_client_secrets_file(str(client),SCOPES).run_local_server(port=0)
    token.parent.mkdir(exist_ok=True); token.write_text(creds.to_json(),encoding='utf-8')
    return gspread.authorize(creds).open_by_key(ID).worksheet(tab).get('A1:GX9376',value_render_option='UNFORMATTED_VALUE')

def excel_rows(file,tab):
    from openpyxl import load_workbook
    wb=load_workbook(file,read_only=True,data_only=True)
    try: return [list(r) for r in wb[tab].iter_rows(max_col=205,values_only=True)]
    finally: wb.close()
