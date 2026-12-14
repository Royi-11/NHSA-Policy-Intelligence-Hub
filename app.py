import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
DB=Path(__file__).with_name('policies.db')
SOURCE='https://www.nhsa.gov.cn/col/col104/index.html'
def conn():
 c=sqlite3.connect(DB);c.execute('CREATE TABLE IF NOT EXISTS policies (url TEXT PRIMARY KEY,title TEXT,issue_date TEXT,category TEXT,summary TEXT,added_at TEXT)');return c
def classify(title):
 rules={'NRDL/医保目录':['目录','谈判','续约','竞价'],'药品价格':['价格','挂网'],'集中采购':['集采','采购'],'医保支付':['支付','DRG','DIP'],'商业保险':['商保','商业健康'],'基金监管':['基金','监管']}
 return next((k for k,words in rules.items() if any(w.lower() in title.lower() for w in words)),'其他')
def collect():
 r=requests.get(SOURCE,timeout=20,headers={'User-Agent':'NHSA-Policy-Monitor/1.0 (manual research prototype)'})
 r.raise_for_status();r.encoding=r.apparent_encoding
 soup=BeautifulSoup(r.text,'html.parser');rows=[]
 for a in soup.select('a[href]'):
  title=a.get_text(' ',strip=True);href=a.get('href','')
  if len(title)<12 or len(title)>180 or not any(x in title for x in ['医保','医疗保障','药品','支付','价格','采购','目录']):continue
  from urllib.parse import urljoin
  url=urljoin(SOURCE,href)
  if urlparse(url).hostname not in ('www.nhsa.gov.cn','nhsa.gov.cn'):continue
  rows.append((url,title,'',classify(title),'',datetime.now().isoformat(timespec='seconds')))
 c=conn();before=c.total_changes
 c.executemany('INSERT OR IGNORE INTO policies VALUES (?,?,?,?,?,?)',rows);added=c.total_changes-before;c.commit();c.close()
 return len(rows),added
st.set_page_config(page_title='NHSA Policy Intelligence Hub',layout='wide')
st.title('国家医保政策智能监测平台 | NHSA Policy Intelligence Hub')
st.caption('V1.0 原型：官方政策列表采集、去重、规则分类、检索和可追溯链接。AI 摘要及 Copilot 接入为后续模块。')
with st.sidebar:
 st.header('数据维护')
 if st.button('手动检查官网更新'):
  try:
   seen,added=collect();st.success(f'识别候选链接 {seen} 条，新增 {added} 条。请人工核验。')
  except Exception as e:st.error(f'采集失败：{e}。官网可能使用动态加载或限制自动访问；可改用 CSV 导入。')
 uploaded=st.file_uploader('导入政策 CSV（title,url,issue_date）',type=['csv'])
 if uploaded and st.button('导入 CSV'):
  df=pd.read_csv(uploaded).fillna('');required={'title','url','issue_date'}
  if not required.issubset(df.columns):st.error('缺少字段：title,url,issue_date')
  else:
   c=conn()
   for _,x in df.iterrows():
    if urlparse(str(x.url)).scheme not in ('https','http'):continue
    c.execute('INSERT OR IGNORE INTO policies VALUES (?,?,?,?,?,?)',(str(x.url),str(x.title),str(x.issue_date),classify(str(x.title)),'',datetime.now().isoformat(timespec='seconds')))
   c.commit();c.close();st.success('导入完成')
c=conn();df=pd.read_sql_query('SELECT * FROM policies ORDER BY issue_date DESC,added_at DESC',c);c.close()
a,b,c=st.columns(3);a.metric('已收录政策',len(df));b.metric('政策分类',df.category.nunique() if len(df) else 0);c.metric('数据来源','国家医保局官网')
q=st.text_input('关键词搜索（标题/分类）')
category=st.selectbox('政策分类',['全部']+sorted(df.category.unique().tolist()))
if q:df=df[df.title.str.contains(q,case=False,na=False,regex=False)|df.category.str.contains(q,case=False,na=False,regex=False)]
if category!='全部':df=df[df.category==category]
st.dataframe(df[['issue_date','title','category','url','added_at']],hide_index=True,use_container_width=True,column_config={'url':st.column_config.LinkColumn('官方原文')})
st.download_button('导出当前结果 CSV',df.to_csv(index=False).encode('utf-8-sig'),'nhsa_policies.csv','text/csv')
st.info('重要：官网列表可能由 JavaScript 动态加载，首次采集结果需核对；本原型不保证完整性或实时性。请勿将规则分类视为政策法律解释。')
