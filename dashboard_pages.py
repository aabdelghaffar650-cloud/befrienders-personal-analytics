"""Shared dashboard sections. PDF and UI consume identical filtered data and figures."""
import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PAGES = ('Overview','HIV Testing','Distribution','Services','Outreach','Demographics','Data Quality')
C=['#38e7fa','#a37dff','#73ffd1','#ffb97b','#ff91b0']

def render_page(ui,page,df,quality,f,dates,workers,areas,visits):
    first=f[f.visit==0]; positive=f[f.hiv_result=='Positive']; negative=f[f.hiv_result=='Negative']
    def total(k): return f[k].sum()
    def cards(items):
        if hasattr(ui, "cards"):
            return ui.cards(items)
        for col,(name,value,color) in zip(ui.columns(len(items)),items):
            with col: ui.markdown(f'<div class="metric" style="--accent:{color}"><small>{html.escape(name)}</small><strong>{value:,.0f}</strong></div>',unsafe_allow_html=True)
    def plot(fig):
        fig.update_layout(template='plotly_dark',paper_bgcolor='#0e1729',plot_bgcolor='#0e1729',font_color='#cbd9ee',margin=dict(l=35,r=25,t=48,b=35),legend_title_text='',height=330)
        fig.update_xaxes(gridcolor='#263750'); fig.update_yaxes(gridcolor='#263750')
        ui.plotly_chart(fig,use_container_width=True,config={'displaylogo':False})
    def monthly(keys,title):
        m=f.assign(Month=f.date.dt.to_period('M').astype(str)).groupby('Month')[keys].sum().reset_index()
        plot(px.bar(m,x='Month',y=keys,barmode='group',title=title,color_discrete_sequence=C))
    def bars(labels,values,title):
        plot(go.Figure(go.Bar(x=values,y=labels,orientation='h',marker_color=[C[i%len(C)] for i in range(len(labels))],text=values,textposition='auto')).update_layout(title=title))
    services={'HIV information':'info','Syphilis service':'syphilis','Psychosocial support':'psych','OST / harm reduction':'ost','Other referrals provided':'referral','All requested services fulfilled':'fulfilled','Risk assessment (first visit)':'risk'}
    commodities=['syringes','condoms','lubricants']
    ui.title(page)
    if page=='Overview':
        cards([('Unique beneficiaries',f.code.nunique(),C[0]),('First visits',len(first),C[1]),('Follow-up visits',len(f)-len(first),C[2]),('Total visits',len(f),C[3])])
        cards([('Rapid HIV tests',total('hiv_test'),C[0]),('Rapid positive',len(positive),C[4]),('Rapid negative',len(negative),C[2]),('Confirmed positive*',(first.confirm_result=='Positive').sum(),C[3])])
        a,b=ui.columns(2)
        with a:
            m=f.assign(Month=f.date.dt.to_period('M').astype(str),Type=f.visit.map(lambda n:'First visit' if n==0 else 'Follow-up')).groupby(['Month','Type']).size().reset_index(name='Visits'); plot(px.bar(m,x='Month',y='Visits',color='Type',barmode='group',title='Monthly visits',color_discrete_sequence=C))
        with b: plot(go.Figure(go.Pie(labels=['Negative','Positive','Unclassified'],values=[len(negative),len(positive),total('hiv_test')-len(positive)-len(negative)],hole=.72,marker_colors=[C[2],C[4],C[3]])).update_layout(title='Rapid HIV results'))
        cards([(k.title(),total(k),C[i]) for i,k in enumerate(commodities)])
        bars(list(services),[int(total(k)) for k in services.values()],'Services provided • visit counts')
        ui.caption('* Confirmatory records are attributed to the first visit date, not the actual confirmation date (not available).')
    elif page=='HIV Testing':
        cards([('Rapid tests',total('hiv_test'),C[0]),('Positive',len(positive),C[4]),('Negative',len(negative),C[2]),('Unclassified',total('hiv_test')-len(positive)-len(negative),C[3])])
        ui.metric('Positive share among classified rapid tests',f'{len(positive)/(len(positive)+len(negative)):.2%}' if len(positive)+len(negative) else '—')
        monthly(['hiv_test'],'Monthly rapid tests')
        m=f[f.hiv_result.isin(['Positive','Negative'])].assign(Month=lambda x:x.date.dt.to_period('M').astype(str)).groupby(['Month','hiv_result']).size().reset_index(name='Count'); plot(px.bar(m,x='Month',y='Count',color='hiv_result',color_discrete_map={'Positive':C[4],'Negative':C[2]},barmode='group',title='Monthly results'))
        ui.subheader('Confirmatory records • first visit cohort')
        cards([('Confirmatory referrals',first.confirm_referral.sum(),C[0]),('Confirmed positive',(first.confirm_result=='Positive').sum(),C[4]),('Confirmed negative',(first.confirm_result=='Negative').sum(),C[2]),('Treatment referrals',first.treatment.sum(),C[3])])
        confirmed=set(df.loc[df.confirm_result.isin(['Positive','Negative']),'code']); ui.metric('Rapid-positive beneficiaries without any recorded confirmatory result (all loaded dates)',positive.loc[~positive.code.isin(confirmed),'code'].nunique())
        ui.caption('Confirmation and treatment are recorded once per beneficiary row; exact dates and links to individual follow-up tests are not available.')
    elif page=='Distribution':
        cards([(k.title(),total(k),C[i]) for i,k in enumerate(commodities)])
        monthly(commodities,'Primary distribution by month')
        ui.dataframe(pd.DataFrame({'Item':commodities,'Requested':[total(k+'_requested') for k in commodities],'Provided':[total(k) for k in commodities],'Visits marked provided':[total(k+'_given') for k in commodities]}),hide_index=True,use_container_width=True)
        ui.subheader('Secondary distribution • separate quantities')
        cards([(k.title(),total('secondary_'+k),C[i]) for i,k in enumerate(commodities)])
        ui.metric('Visits with secondary beneficiary recorded',total('secondary_beneficiary'))
        monthly(['secondary_'+k for k in commodities],'Secondary distribution by month')
    elif page=='Services':
        items=list(services.items()); cards([(n,total(k),C[i%5]) for i,(n,k) in enumerate(items[:4])]); cards([(n,total(k),C[i%5]) for i,(n,k) in enumerate(items[4:])]); monthly(list(services.values())[:5],'Monthly services provided')
        pairs={'HIV information':('info_need','info'),'Syphilis':('syphilis_need','syphilis'),'Psychosocial':('psych_need','psych'),'OST':('ost_need','ost'),'Other referrals':('referral_need','referral'),'HIV test (follow-ups only)':('hiv_need','hiv_given')}
        ui.dataframe(pd.DataFrame([{'Service':n,'Needed':(f if a!='hiv_need' else f[f.visit>0])[a].sum(),'Provided':(f if a!='hiv_need' else f[f.visit>0])[b].sum()} for n,(a,b) in pairs.items()]),hide_index=True,use_container_width=True)
        types=f.loc[f.referral_type.str.strip().ne(''),'referral_type'].value_counts(); ui.subheader('Recorded referral types'); ui.dataframe(types.rename('Visits'),use_container_width=True)
        ui.caption('Syphilis is recorded as a service flag, not as a positive/negative result. Referral categories are normalized before grouping.')
    elif page=='Outreach':
        ui.caption('Follow-up worker is not independently recorded; attribution uses the worker on the beneficiary row.')
        a=f.groupby('worker').agg(Visits=('code','size'),Beneficiaries=('code','nunique'),HIV_tests=('hiv_test','sum'),Syringes=('syringes','sum'),Condoms=('condoms','sum'),Lubricants=('lubricants','sum'),Syphilis=('syphilis','sum'),Psychosocial=('psych','sum'),OST=('ost','sum'),Referrals=('referral','sum')).reset_index(); plot(px.bar(a,x='worker',y='Visits',color_discrete_sequence=C,title='Visits by registered worker')); ui.dataframe(a,hide_index=True,use_container_width=True)
    elif page=='Demographics':
        u=f.sort_values('date').drop_duplicates('code'); a=u.gender.value_counts(); plot(go.Figure(go.Pie(labels=a.index,values=a.values,hole=.65,marker_colors=C)).update_layout(title='Unique beneficiaries by gender')); a=u.area.value_counts(); bars(list(a.index),list(a.values),'Unique beneficiaries by recorded area'); plot(px.histogram(u,x='age',title='Recorded age distribution',color_discrete_sequence=C)); ui.metric('First visits with prior prevention service',first.prior_service.sum())
    else:
        ui.caption('Quality checks follow the selected visit dates, worker, area and visit type. Undated issues are shown separately.')
        q=quality.copy()
        if workers: q=q[q.worker.isin(workers)]
        if areas: q=q[q.area.isin(areas)]
        if visits: q=q[q.Visit.isin(visits)]
        undated=q[q['Visit date'].isna()]
        q=q[q['Visit date'].notna()]
        if len(dates)==2: q=q[q['Visit date'].dt.date.between(*dates)]
        cards([('Issues in period',len(q),C[4]),('Affected source rows',q.row.nunique(),C[3]),('Undated issues',len(undated),C[1])])
        def details(data):
            d=data[['Issue','Serial','Visit date','Visit','Cell','Original value','worker','area']].copy()
            d['Visit']=d.Visit.map(lambda n:'First visit' if n==0 else f'Follow-up {n}')
            d['Visit date']=d['Visit date'].dt.strftime('%Y-%m-%d')
            ui.dataframe(d,hide_index=True,use_container_width=True)
        if q.empty: ui.success('No dated issues found for the selected filters.')
        else:
            ui.dataframe(q.Issue.value_counts().rename_axis('Issue').reset_index(name='Count'),hide_index=True,use_container_width=True)
            details(q)
        if not undated.empty:
            with ui.expander('Undated issues — cannot assign to a selected period'):
                details(undated)

