import pandas as pd
import re
import unicodedata

def clean(x):
    if x is None: return ''
    s=unicodedata.normalize('NFKC',str(x))
    s=''.join(c for c in s if unicodedata.category(c) not in {'Cf','Mn'} and c!='ـ')
    s=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in s)
    s=re.sub(r'(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])',' ',s)
    return re.sub(r'\s+',' ',s).strip()

def norm(x):
    return clean(x).lower().translate(str.maketrans('أإآٱى','ااااي'))

def category(x, fallback=''):
    return norm(x) or fallback

def yes(x): return norm(x) in {'نعم','yes','true','1','تم','مقدم'}
def result(x):
    s=norm(x)
    return 'Positive' if s in {'ايجابي','positive','reactive'} else 'Negative' if s in {'سلبي','negative','non-reactive','non reactive'} else 'Unknown' if s else ''
def date(x):
    if isinstance(x,(int,float)) and 20000<x<80000: return pd.Timestamp('1899-12-30')+pd.Timedelta(days=x)
    return pd.to_datetime(x,dayfirst=True,errors='coerce') if x not in (None,'') else pd.NaT

def number(x):
    try:
        n=float(clean(x).replace(',','').replace('٬','').replace('٫','.'))
        return n if __import__('math').isfinite(n) else None
    except (ValueError,TypeError): return None

FIRST={'info_need':23,'info':24,'condoms_need':25,'condoms_requested':26,'condoms_given':27,'condoms':28,'lubricants_need':29,'lubricants_requested':30,'lubricants_given':31,'lubricants':32,'syphilis_need':33,'syphilis':34,'psych_need':35,'psych':36,'syringes_need':37,'syringes_requested':38,'syringes_given':39,'syringes':40,'ost_need':41,'ost':42,'referral_need':43,'referral':44,'referral_type':45,'fulfilled':46,'hiv_given':47,'hiv_result':48,'confirm_referral':49,'confirm_result':50,'treatment':51,'secondary_syringes':52,'secondary_lubricants':53,'secondary_condoms':54,'secondary_beneficiary':55,'risk':22,'prior_service':20}
FOLLOW={'info_need':1,'info':2,'condoms_need':3,'condoms_requested':4,'condoms_given':5,'condoms':6,'lubricants_need':7,'lubricants_requested':8,'lubricants_given':9,'lubricants':10,'syphilis_need':11,'syphilis':12,'psych_need':13,'psych':14,'syringes_need':15,'syringes_requested':16,'syringes_given':17,'syringes':18,'hiv_need':19,'hiv_given':20,'hiv_result':21,'ost_need':22,'ost':23,'referral_need':24,'referral':25,'referral_type':26,'fulfilled':27}
QUANTITIES=[k for k in FIRST if k.endswith('_requested') or k.startswith('secondary_') and k!='secondary_beneficiary']+['condoms','lubricants','syringes']
FIELDS=sorted(set(FIRST)|set(FOLLOW))

def validate(rows):
    if len(rows)<4: raise ValueError('Missing four header rows')
    h=rows[1]; checks={3:'تاريخ الزيارة',16:'الكود مجمع',48:'نتيجة التحليل السريع',50:'نتيجة التحليل التاكيدي',202:'اجمالي عدد الواقيات الذكرية المقدمة'}
    for p,label in checks.items():
        if len(h)<p or norm(h[p-1])!=norm(label): raise ValueError(f'Unexpected source layout at column {p}')
    for p in [57,86,115,144,173]:
        if len(h)<p+21 or 'متابعة' not in norm(h[p-1]) or norm(h[p+20])!='نتيجة التحليل السريع': raise ValueError(f'Unexpected follow-up layout at {p}')
    for p,k in [(28,'مقدم'),(32,'مقدم'),(40,'مقدم'),(34,'مقدم'),(36,'مقدم'),(42,'ost'),(44,'خدمات اخري')]:
        if k not in norm(h[p-1]): raise ValueError(f'Unexpected service column {p}')

def excel_col(n):
    out=''
    while n:
        n,r=divmod(n-1,26); out=chr(65+r)+out
    return out

QUALITY_COLUMNS=['Issue','Serial','Visit date','Visit','Cell','Original value','worker','area','row']

def transform(rows):
    validate(rows); records=[]; quality=[]
    for rn,row in enumerate(rows[4:],5):
        def at(p): return row[p-1] if p<=len(row) else ''
        base={'code':norm(at(16)),'worker':category(at(4),'Unknown'),'area':category(at(6),'Unknown'),'gender':category(at(19),'Unknown'),'age':number(at(18)),'serial':at(1)}
        def issue(msg,dt,visit,p,x):
            quality.append(dict(zip(QUALITY_COLUMNS,[msg,base['serial'],dt,visit,f'{excel_col(p)}{rn}' if p else '',str(x) if x is not None else '',base['worker'],base['area'],rn])))
        for visit,p,m in [(0,3,FIRST)]+[(i,57+(i-1)*29,{k:57+(i-1)*29+v for k,v in FOLLOW.items()}) for i in range(1,6)]:
            dt=date(at(p)); vals={k:at(j) for k,j in m.items()}
            if pd.isna(dt):
                if any(norm(v) not in {'','لا','no','0','false','0.0'} for v in vals.values()): issue('Service data without valid visit date',dt,visit,p,at(p))
                continue
            if not base['code']:
                issue('Visit without beneficiary code',dt,visit,16,at(16)); continue
            rec={**base,'date':dt,'visit':visit,'row':rn}
            for k in FIELDS:
                x=vals.get(k,'')
                if k in QUANTITIES:
                    n=0 if norm(x) in {'','لا','no','false'} else number(x)
                    rec[k]=n if n is not None and n>=0 else 0
                    if n is None or n<0: issue('Invalid distribution quantity: '+k,dt,visit,m[k],x)
                elif k in {'hiv_result','confirm_result'}: rec[k]=result(x)
                elif k=='referral_type': rec[k]=category(x)
                elif k=='secondary_beneficiary': rec[k]=yes(x) or (number(x) or 0)>0
                else: rec[k]=yes(x)
            rec['hiv_test']=rec['hiv_given'] or rec['hiv_result'] in {'Positive','Negative'}
            if rec['hiv_result'] and not rec['hiv_given']: issue('Rapid result without marked test',dt,visit,m['hiv_result'],vals['hiv_result'])
            if rec['hiv_given'] and rec['hiv_result'] not in {'Positive','Negative'}: issue('Rapid test without classified result',dt,visit,m['hiv_result'],vals['hiv_result'])
            records.append(rec)
    cols=['code','worker','area','gender','age','serial','date','visit','row']+FIELDS+['hiv_test']
    df=pd.DataFrame(records,columns=cols)
    if not df.empty:
        for _,r in df[df.duplicated(['code','date','visit'],keep=False)].iterrows():
            p=3 if r.visit==0 else 57+(r.visit-1)*29
            quality.append(dict(zip(QUALITY_COLUMNS,['Possible duplicate visit record',r.serial,r.date,r.visit,f'{excel_col(p)}{r.row}',str(r.date),r.worker,r.area,r.row])))
    q=pd.DataFrame(quality,columns=QUALITY_COLUMNS)
    q['Visit date']=pd.to_datetime(q['Visit date'])
    return df,q
