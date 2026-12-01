from pathlib import Path
from datetime import datetime
import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from engine import transform
from source import google_rows,excel_rows
ROOT=Path(__file__).resolve().parent

def render(cloud=True):
    st.set_page_config(page_title='Befrienders | Personal Analytics',layout='wide',initial_sidebar_state='expanded')
    if cloud:
        from cloud_auth import require_owner
        require_owner()
    st.markdown('<style>'+ (ROOT/'style.css').read_text()+'</style>',unsafe_allow_html=True)
    st.markdown('<div class="brand"><span class="brandmark"><i>BF</i></span><span class="brandname"><strong>BEFRIENDERS</strong><small>IMPACT INTELLIGENCE · PERSONAL ANALYTICS</small></span></div>',unsafe_allow_html=True)
    C=['#38e7fa','#a37dff','#73ffd1','#ffb97b','#ff91b0']
    with st.sidebar:
        st.caption('PRIVATE • CLOUD • READ ONLY' if cloud else 'PRIVATE • LOCAL • READ ONLY')
        if cloud and st.button('Sign out'):
            st.session_state.clear()
            st.logout()
            st.stop()
        mode=st.radio('Data source',['Google Sheets','Excel snapshot'])
        tab=st.selectbox('Source tab',['IDUs','IDUs_PILOT_WORKING'],help='IDUs is the protected reference; working tab may include test records.')
        uploaded=st.file_uploader('Excel snapshot',type=['xlsx']) if mode=='Excel snapshot' else None
        if st.button('Connect / Refresh',type='primary',use_container_width=True):
            try:
                rows=google_rows(tab, cloud=cloud) if mode=='Google Sheets' else excel_rows(uploaded,tab)
                df,quality=transform(rows)
                st.session_state['dataset']=(df,quality,datetime.now(),mode,tab)
            except Exception as exc:
                st.error(f'Load failed ({type(exc).__name__}). Check credentials, sheet layout and selected file.')
        page=st.radio('Navigation',['Overview','HIV Testing','Distribution','Services','Outreach','Demographics','Data Quality'])
    if 'dataset' not in st.session_state:
        st.title('Personal analytics')
        st.info('Select the source and click Connect / Refresh. No example figures are displayed.')
        st.stop()
    df,quality,stamp,loaded_mode,loaded_tab=st.session_state['dataset']
    st.caption(f'{loaded_mode} • {loaded_tab} • Loaded {stamp:%Y-%m-%d %H:%M:%S} • Read-only snapshot')
    if (mode,tab)!=(loaded_mode,loaded_tab): st.warning('Displayed data belongs to the last successful load. Refresh to change source.')
    if df.empty: st.warning('No valid dated visits found.'); st.stop()
    with st.sidebar:
        dates=st.date_input('Visit date range',(df.date.min().date(),df.date.max().date()))
        workers=st.multiselect('Registered outreach worker',sorted(df.worker.unique()))
        areas=st.multiselect('Area',sorted(df.area.unique()))
        visits=st.multiselect('Visit type',list(range(6)),format_func=lambda n:'First visit' if n==0 else f'Follow-up {n}')
    f=df.copy()
    if len(dates)==2: f=f[f.date.dt.date.between(*dates)]
    if workers: f=f[f.worker.isin(workers)]
    if areas: f=f[f.area.isin(areas)]
    if visits: f=f[f.visit.isin(visits)]
    from dashboard_pages import render_page, PAGES
    if st.sidebar.button('Export PDF', use_container_width=True):
        from pdf_export import export_dialog
        export_dialog(page, df, quality, f, dates, workers, areas, visits, stamp, loaded_mode, loaded_tab)
    render_page(st,page,df,quality,f,dates,workers,areas,visits)


if __name__ == "__main__":
    render(cloud=True)
