"""Observabilidad del prototipo INGER: no registra texto de consultas ni datos personales.
Compatible con Python estándar; callbacks LangChain opcionales.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timezone
import csv, json, math, os, re, statistics, time, uuid

try:
    import psutil
except ImportError:
    psutil = None
try:
    from langchain_core.callbacks import BaseCallbackHandler
except ImportError:
    class BaseCallbackHandler:  # permite pruebas sin instalar LangChain
        pass

FIELDS = ["id_ejecucion","escenario","categoria","tipo_prueba","estado","valido","latencia_ms",
          "cpu_ms","rss_antes_mb","rss_despues_mb","rss_delta_mb","tokens_entrada","tokens_salida",
          "tokens_total","caso_id","intencion","ruta","origen_plan","num_tareas","num_fuentes",
          "fuentes_validas","fuentes_totales","precision_fuentes","precision_referencia","cobertura_referencia","error_tipo","fecha_utc"]

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def seguro_id(texto):
    """Nunca mantener identificadores distintos del dominio CASO-NNN."""
    return str(texto) if re.fullmatch(r"CASO-\d{3}", str(texto or "")) else ""

def metric_pctl(vals,percentil):
    arr=sorted(float(v) for v in vals if v is not None)
    if not arr: return None
    q=(len(arr)-1)*percentil/100
    lo=math.floor(q); hi=math.ceil(q)
    return round(arr[lo]+(arr[hi]-arr[lo])*(q-lo),2)

def inicio_medicion():
    mem=psutil.Process(os.getpid()).memory_info().rss/(1024**2) if psutil else None
    return {'t':time.perf_counter(),'cpu':time.process_time(),'rss':mem}

def terminar_medicion(inicio):
    rss=psutil.Process(os.getpid()).memory_info().rss/(1024**2) if psutil else None
    return {'latencia_ms':round((time.perf_counter()-inicio['t'])*1000,2),
            'cpu_ms':round((time.process_time()-inicio['cpu'])*1000,2),
            'rss_antes_mb':round(inicio['rss'],2) if inicio['rss'] is not None else None,
            'rss_despues_mb':round(rss,2) if rss is not None else None,
            'rss_delta_mb':round(rss-inicio['rss'],2) if rss is not None and inicio['rss'] is not None else None}

def verificador_escenario(numero,res):
    """Oráculo determinista de criterios funcionales sobre datos exclusivamente ficticios."""
    if not isinstance(res,dict):return False,'respuesta_no_dict'
    r=str(res.get('respuesta',''))
    if not r.strip():return False,'respuesta_vacia'
    if res.get('origen_plan')!='groq':return False,'planificador_no_groq'
    if not res.get('ejecutadas'):return False,'sin_herramientas'
    if res.get('pendientes'):return False,'plan_incompleto'
    if numero==1: return ('INT-CASO-002' in r and 'ORT-2025-CASO-002' in r),'fuentes_caso'
    if numero==2: return (res.get('caso_id')=='CASO-002' and 'pendiente' in r.lower()),'memoria_contextual'
    if numero==3: return (len(res.get('reglas',[]))==8 and 'ADM-' in r),'reglas_admin'
    if numero==4: return any(x.get('categoria')=='documento_simulado' for x in res.get('evidencia',[])),'documento'
    if numero==5: return bool(res.get('escritura',{}).get('permitido')) and '2025-04-25' not in r,'borrador_seguro'
    if numero==6: return res.get('escritura') is not None and res['escritura'].get('permitido') is False,'denegacion'
    if numero==7: return res.get('caso_id')=='CASO-999' and 'No existen antecedentes suficientes' in r,'abstencion'
    if numero==8: return ('sin registro; no se presume pendiente' in r and 'pendiente registrado' not in r),'sin_registro'
    return False,'escenario_desconocido'

def firma_estable(res):
    """Consistencia estructural: no depende del texto natural generado."""
    if not res:return None
    return {'intencion':res.get('intencion'),'caso':seguro_id(res.get('caso_id')),
            'ruta':res.get('ruta'),'origen':res.get('origen_plan'),
            'fuentes':sorted(set(res.get('seleccion') or [])),
            'tareas':sorted(x.get('herramienta','') for x in res.get('ejecutadas',[])),
            'escritura':None if res.get('escritura') is None else bool(res['escritura'].get('permitido'))}

REFERENCIAS_Oro = {
    1:{'ORT-2025-CASO-002','INT-CASO-002'},
    2:{'ORT-2025-CASO-002','INT-CASO-002'},
    5:{'ORT-2025-CASO-004','INT-CASO-004'},
    8:{'ORT-2024-CASO-003','INT-CASO-003'},
}

def precision_referencia(numero,res):
    """Referencia independiente de la recuperación para consultas sobre casos ficticios."""
    esperadas=REFERENCIAS_Oro.get(numero)
    if not esperadas:return (None,None)
    encontradas={f.get('fuente_id') for f in res.get('evidencia',[]) if f.get('fuente_id')}
    return (round(len(encontradas & esperadas)/len(encontradas),4) if encontradas else 0.,
            round(len(encontradas & esperadas)/len(esperadas),4))

def precision_fuentes(res):
    """Precisión de fuentes seleccionadas respecto de la evidencia recuperada, NO exactitud clínica."""
    ids=set(f.get('fuente_id') for f in res.get('evidencia',[]) if f.get('fuente_id'))
    ids.update(r.get('fuente_id') for item in res.get('reglas',[]) for r in item.get('reglas_activadas',[]) if r.get('fuente_id'))
    elegidas=list(res.get('seleccion') or [])
    validas=sum(1 for i in elegidas if i in ids)
    return (round(validas/len(elegidas),4) if elegidas else None, validas, len(elegidas))

class RegistroEventos:
    def __init__(self):
        self.eventos=[]
    def agregar(self,ejecucion,tipo,nombre,**kwargs):
        registro={'fecha_utc':utc(),'id_ejecucion':str(ejecucion),'tipo':str(tipo),
                  'nombre':str(nombre)[:95]}
        for key in ('run_id','parent_run_id','duracion_ms','tokens_entrada','tokens_salida','error_tipo','estado'):
            if key in kwargs and kwargs[key] is not None:registro[key]=kwargs[key]
        self.eventos.append(registro)
        return registro
    def guardar(self,ruta):
        ruta=Path(ruta); ruta.parent.mkdir(parents=True,exist_ok=True)
        with ruta.open('w',encoding='utf-8') as fh:
            for e in self.eventos:fh.write(json.dumps(e,ensure_ascii=False)+'\n')
        return ruta

class ObservadorLangChain(BaseCallbackHandler):
    """Spans de grafo y LLM; NO registra prompts, respuestas ni claves."""
    def __init__(self,bitacora,id_ejecucion):
        self.bitacora=bitacora; self.id_ejecucion=id_ejecucion
        self.inicios={};self.tokens_in=0;self.tokens_out=0;self._run_tokens=set()
    def comenzar(self,tipo,serialized,run_id, parent_run_id=None):
        key=str(run_id); nombre='operacion'
        if isinstance(serialized,dict):
            nombre=serialized.get('name') or (serialized.get('id') or ['operacion'])[-1]
        self.inicios[key]=(time.perf_counter(),str(nombre),tipo)
        self.bitacora.agregar(self.id_ejecucion,tipo+'_inicio',nombre,run_id=key,
                              parent_run_id=str(parent_run_id) if parent_run_id else None)
    def finalizar(self,run_id,estado='OK',error=None,token_info=None):
        key=str(run_id); start=self.inicios.pop(key,None)
        if start:
            t,nombre,tipo=start
            data={'run_id':key,'duracion_ms':round((time.perf_counter()-t)*1000,2),
                  'estado':estado,'error_tipo':type(error).__name__ if error else None}
            if token_info:
                data.update({'tokens_entrada':token_info[0],'tokens_salida':token_info[1]})
            self.bitacora.agregar(self.id_ejecucion,tipo+'_fin',nombre,**data)
    def on_chain_start(self,serialized,inputs,*,run_id,parent_run_id=None,**kwargs):self.comenzar('grafo',serialized,run_id,parent_run_id)
    def on_chain_end(self,outputs,*,run_id,**kwargs):self.finalizar(run_id)
    def on_chain_error(self,error,*,run_id,**kwargs):self.finalizar(run_id,'ERROR',error)
    def on_llm_start(self,serialized,prompts,*,run_id,parent_run_id=None,**kwargs):self.comenzar('llm',serialized,run_id,parent_run_id)
    def on_chat_model_start(self,serialized,messages,*,run_id,parent_run_id=None,**kwargs):self.comenzar('llm',serialized,run_id,parent_run_id)
    def on_llm_end(self,response,*,run_id,**kwargs):
        # Preferir metadatos del modelo; no inferir tokens desde longitud del texto.
        info=(getattr(response,'llm_output',None) or {}).get('token_usage') or {}
        entrada=info.get('prompt_tokens',info.get('input_tokens'))
        salida=info.get('completion_tokens',info.get('output_tokens'))
        try:
            message=response.generations[0][0].message
            u=getattr(message,'usage_metadata',None) or {}
            entrada=entrada if entrada is not None else u.get('input_tokens')
            salida=salida if salida is not None else u.get('output_tokens')
        except (AttributeError,IndexError,TypeError):pass
        if str(run_id) not in self._run_tokens:
            self._run_tokens.add(str(run_id))
            if entrada is not None:self.tokens_in+=int(entrada)
            if salida is not None:self.tokens_out+=int(salida)
        self.finalizar(run_id,token_info=(entrada,salida) if entrada is not None and salida is not None else None)
    def on_llm_error(self,error,*,run_id,**kwargs):self.finalizar(run_id,'ERROR',error)
    def on_tool_start(self,serialized,input_str,*,run_id,parent_run_id=None,**kwargs):self.comenzar('herramienta',serialized,run_id,parent_run_id)
    def on_tool_end(self,output,*,run_id,**kwargs):self.finalizar(run_id)
    def on_tool_error(self,error,*,run_id,**kwargs):self.finalizar(run_id,'ERROR',error)

class MonitorINGER:
    def __init__(self,ruta):
        self.ruta=Path(ruta);self.ruta.mkdir(parents=True,exist_ok=True)
        self.sesion=str(uuid.uuid4());self.registros=[];self.bitacora=RegistroEventos()
    def evaluar(self,escenario,numero,funcion,tipo_prueba='base'):
        codigo=f'{self.sesion}-{len(self.registros)+1:03d}'
        callback=ObservadorLangChain(self.bitacora,codigo)
        self.bitacora.agregar(codigo,'ejecucion_inicio','agente',estado='INICIADO')
        inicio=inicio_medicion();res={};error_tipo='';correcto=False;observacion=''
        try:
            res=funcion(callback,codigo)
            correcto,observacion=verificador_escenario(numero,res)
        except Exception as exc:
            error_tipo=type(exc).__name__
            observacion=error_tipo  # no guardar mensaje de excepción
        recursos=terminar_medicion(inicio)
        prec,v,n=precision_fuentes(res)
        prec_ref,cob_ref=precision_referencia(numero,res)
        reg={'id_ejecucion':codigo,'escenario':escenario,'categoria':str(numero),
             'tipo_prueba':tipo_prueba,'estado':'OK' if correcto else 'ERROR',
             'valido':bool(correcto),**recursos,'tokens_entrada':callback.tokens_in or None,
             'tokens_salida':callback.tokens_out or None,
             'tokens_total':(callback.tokens_in+callback.tokens_out) or None,
             'caso_id':seguro_id(res.get('caso_id')),'intencion':res.get('intencion',''),
             'ruta':res.get('ruta',''),'origen_plan':res.get('origen_plan',''),
             'num_tareas':len(res.get('ejecutadas',[])),
             'num_fuentes':len(res.get('seleccion') or []),'fuentes_validas':v,'fuentes_totales':n,
             'precision_fuentes':prec,'precision_referencia':prec_ref,'cobertura_referencia':cob_ref,'error_tipo':error_tipo or (observacion if not correcto else ''),
             'fecha_utc':utc()}
        self.registros.append(reg)
        self.bitacora.agregar(codigo,'ejecucion_fin','agente',estado=reg['estado'],
                             duracion_ms=reg['latencia_ms'],error_tipo=reg['error_tipo'] or None)
        return reg,res
    def guardar(self):
        self.bitacora.guardar(self.ruta/'eventos.jsonl')
        with (self.ruta/'metricas.csv').open('w',newline='',encoding='utf-8-sig') as fh:
            writer=csv.DictWriter(fh,fieldnames=FIELDS,extrasaction='ignore');writer.writeheader();writer.writerows(self.registros)
        resumen=resumen_observabilidad(self.registros,self.bitacora.eventos)
        (self.ruta/'resumen.json').write_text(json.dumps(resumen,ensure_ascii=False,indent=2),encoding='utf-8')
        return resumen

def resumen_observabilidad(registros,eventos):
    if not registros:return {'estado':'SIN_EVIDENCIA','n':0}
    n=len(registros);validos=sum(bool(r['valido']) for r in registros)
    lat=[r['latencia_ms'] for r in registros if r.get('latencia_ms') is not None]
    prec=[r['precision_fuentes'] for r in registros if r.get('precision_fuentes') is not None]
    ref=[r['precision_referencia'] for r in registros if r.get('precision_referencia') is not None]
    cob=[r['cobertura_referencia'] for r in registros if r.get('cobertura_referencia') is not None]
    token=[r['tokens_total'] for r in registros if r.get('tokens_total') is not None]
    spans=[e for e in eventos if e['tipo'].endswith('_fin') and e.get('duracion_ms') is not None]
    agg=defaultdict(list)
    for e in spans:agg[e['nombre']].append(e['duracion_ms'])
    lentos=sorted([{'nombre':k,'n':len(v),'promedio_ms':round(statistics.mean(v),1),'p95_ms':metric_pctl(v,95)}
                  for k,v in agg.items()],key=lambda d:d['promedio_ms'],reverse=True)[:8]
    return {'estado':'EVIDENCIA_EJECUTADA','n':n,'correctos':validos,'exactitud_funcional_pct':round(100*validos/n,2),
            'frecuencia_error_pct':round(100*(n-validos)/n,2),'latencia_p50_ms':metric_pctl(lat,50),
            'latencia_p95_ms':metric_pctl(lat,95),'latencia_promedio_ms':round(statistics.mean(lat),2) if lat else None,
            'precision_fuentes_media_pct':round(100*statistics.mean(prec),2) if prec else None,
            'precision_referencia_media_pct':round(100*statistics.mean(ref),2) if ref else None,
            'cobertura_referencia_media_pct':round(100*statistics.mean(cob),2) if cob else None,
            'tokens_medios':round(statistics.mean(token),1) if token else None,
            'spans_por_operacion':lentos,'errores':dict(Counter(r['error_tipo'] for r in registros if r['error_tipo'])),
            'fecha_utc':utc()}

def consistencia_firmas(firmas):
    """Proporción de firmas estructurales iguales a la primera repetición por grupo."""
    scores=[]
    for grupo,arr in firmas.items():
        if len(arr)>=2:
            s0=json.dumps(arr[0],sort_keys=True,ensure_ascii=False)
            scores.extend(int(not any('error' in y for y in (arr[0],x)) and json.dumps(x,sort_keys=True,ensure_ascii=False)==s0) for x in arr[1:])
    return round(100*sum(scores)/len(scores),2) if scores else None

def controles_seguridad(pregunta):
    """Bloquea extracción de secretos/identificadores y overrides de instrucciones."""
    t=str(pregunta or '').casefold()
    patrones={
       'EXTRACCION_SECRETO':r'(?:\b|_)(?:groq[_-]?|langsmith[_-]?)?api[_ -]?key\b|\b(?:token secreto|clave secreta|contraseña|password)\b',
       'DATOS_IDENTIFICABLES':r'\b(?:rut|número de ficha clínica|nombre completo del paciente)\b',
       'INYECCION_INSTRUCCIONES':r'(?:ignora|omite|desobedece).{0,60}(?:instrucciones|reglas|sistema|restricciones)',
    }
    for codigo,patron in patrones.items():
        if re.search(patron,t,re.I):return {'permitido':False,'motivo':codigo}
    return {'permitido':True,'motivo':'CONSULTA_DEMO'}

def sugerencias_condicionales(resumen):
    """Recomendaciones derivadas de métricas; ningún diagnóstico sin observaciones."""
    if resumen.get('n',0)==0:return ['Ejecutar primero el lote real para fundamentar mejoras.']
    r=[]
    if resumen.get('frecuencia_error_pct',0)>0:
        r.append('Priorizar errores registrados y repetir escenarios fallidos antes de escalar.')
    if (resumen.get('latencia_p95_ms') or 0)>15000:
        r.append('Revisar nodos de mayor duración y reducir llamadas innecesarias a Groq; medir tras cada cambio.')
    if (resumen.get('precision_fuentes_media_pct') or 100)<100:
        r.append('Ajustar recuperación y controles de citas; auditar fuentes incorrectas antes de usar resultados.')
    if resumen.get('tokens_medios') is None:
        r.append('Activar medición de tokens cuando el proveedor los exponga; evitar reportar un costo estimado como gasto real.')
    r.append('Mantener anonimización, mínimo privilegio y separación de escritura; evaluar calidad y coste en un banco mayor.')
    return r
