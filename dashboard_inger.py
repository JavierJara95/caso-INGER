"""Dashboard INGER EP3 – ejecutar: streamlit run dashboard_inger.py
Usa solo métricas anonimizadas generadas por INGER_Centro_Gestion_Inteligente_EP3.ipynb.
"""
from pathlib import Path
import os, json
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title='INGER | Observabilidad',layout='wide')
st.title('INGER | Observabilidad del agente')
st.caption('Escenarios y datos completamente ficticios · No apto para decisiones clínicas')
DIR=Path(os.getenv('INGER_OBS_DIR','./observabilidad_ep3'))
archivo=DIR/'metricas.csv'
if not archivo.exists():
    st.info(f'Sin telemetría en {archivo}. Ejecute el notebook EP3 y seleccione la carpeta de resultados.')
    st.stop()

metricas=pd.read_csv(archivo)
metricas['valido']=metricas['valido'].astype(str).str.lower().isin(['true','1','sí'])
base=metricas[metricas['tipo_prueba']=='base'].copy()
if base.empty: st.warning('No hay escenarios base registrados.'); st.stop()

p50=base['latencia_ms'].median()
p95=base['latencia_ms'].quantile(.95)
c1,c2,c3,c4=st.columns(4)
c1.metric('Exactitud funcional',f"{100*base.valido.mean():.1f}%")
c2.metric('Errores',f"{100*(1-base.valido.mean()):.1f}%")
c3.metric('Mediana de latencia',f'{p50:.0f} ms')
c4.metric('P95 de latencia',f'{p95:.0f} ms')

filtro=st.multiselect('Escenarios',options=sorted(base['escenario'].dropna().unique()),default=sorted(base['escenario'].dropna().unique()))
seleccion=base[base['escenario'].isin(filtro)]
if seleccion.empty:st.warning('Sin datos para ese filtro.');st.stop()

st.subheader('Latencia por escenario')
st.plotly_chart(px.bar(seleccion,x='escenario',y='latencia_ms',color='estado',hover_data=['num_tareas','origen_plan'],
              labels={'escenario':'Escenario','latencia_ms':'Latencia (ms)','estado':'Estado'}),use_container_width=True)

izq,der=st.columns(2)
with izq:
    st.subheader('CPU y memoria')
    st.plotly_chart(px.scatter(seleccion,x='cpu_ms',y='rss_delta_mb',color='estado',size='num_tareas',hover_name='escenario',
                 labels={'cpu_ms':'Tiempo CPU (ms)','rss_delta_mb':'Δ memoria RSS (MB)'}),use_container_width=True)
with der:
    st.subheader('Resultado de pruebas')
    est=base['estado'].value_counts().rename_axis('estado').reset_index(name='cantidad')
    st.plotly_chart(px.pie(est,names='estado',values='cantidad',hole=.35),use_container_width=True)

if 'tokens_total' in base and base['tokens_total'].notna().any():
    st.subheader('Tokens reportados por Groq')
    st.plotly_chart(px.bar(base,x='escenario',y='tokens_total',labels={'tokens_total':'Tokens'},color='estado'),use_container_width=True)
else: st.caption('Los tokens no fueron reportados por el proveedor en estos registros. No se estiman artificialmente.')

st.subheader('Detalle de la telemetría')
cols=[c for c in ('escenario','estado','latencia_ms','cpu_ms','rss_delta_mb','precision_fuentes','tokens_total','error_tipo') if c in base.columns]
st.dataframe(seleccion[cols],use_container_width=True,hide_index=True)

resumen=DIR/'resumen.json'
if resumen.exists():
    datos=json.loads(resumen.read_text(encoding='utf-8'))
    st.subheader('Puntos de posible cuello de botella')
    st.dataframe(pd.DataFrame(datos.get('spans_por_operacion',[])),use_container_width=True,hide_index=True)

st.caption('Las medidas corresponden a la ventana de ejecución registrada. No se usan nombres, RUT ni información clínica.')
