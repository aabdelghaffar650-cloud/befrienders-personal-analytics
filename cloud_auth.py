"""Cloud authentication and read-only Sheets access, separate from local OAuth."""
import streamlit as st


def require_owner():
    try:
        owner = str(st.secrets['pilot_owner_email']).strip().casefold()
        logged_in = bool(st.user.is_logged_in)
        if not owner or '@' not in owner:
            raise ValueError('Missing owner email')
    except Exception:
        st.error('Cloud login configuration is incomplete. Check Streamlit Secrets.')
        st.stop()
        return
    if not logged_in:
        st.title('Befrienders | Personal Analytics')
        if st.button('Sign in with Google', type='primary'):
            st.login()
        st.stop()
        return
    email = str(st.user.get('email', '')).strip().casefold()
    verified = str(st.user.get('email_verified', False)).lower() == 'true'
    if not verified or email != owner:
        st.session_state.clear()
        st.error('This Google account is not authorized.')
        if st.button('Sign out'):
            st.logout()
        st.stop()
        return
    if st.session_state.get('_owner_email') != email:
        st.session_state.clear()
        st.session_state['_owner_email'] = email


def sheet_credentials(expected_id, scopes):
    from google.oauth2.service_account import Credentials
    if str(st.secrets['pilot_spreadsheet_id']).strip() != expected_id:
        raise PermissionError('Unexpected spreadsheet ID')
    details = dict(st.secrets['pilot_service_account'])
    if details.get('type') != 'service_account' or not details.get('client_email') or not details.get('private_key'):
        raise ValueError('Invalid service account configuration')
    if list(scopes) != ['https://www.googleapis.com/auth/spreadsheets.readonly']:
        raise PermissionError('Only read-only Sheets scope is permitted')
    return Credentials.from_service_account_info(details, scopes=scopes)
