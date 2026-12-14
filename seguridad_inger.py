"""Controles demostrativos para el prototipo ficticio INGER.

No reemplazan autenticación institucional ni autorizan uso sobre datos reales.
El módulo no necesita claves, herramientas LLM ni acceso a la red.
"""
from __future__ import annotations
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

ROLES = {'lector_demo': {'lectura'}, 'gestor_demo': {'lectura', 'borrador'}}
CASO = re.compile(r'\bCASO-\d{3}\b')
PERSONAL = {
    'CORREO': re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
    'TELEFONO': re.compile(r'(?<!\w)(?:\+?56[ .-]?)?9[ .-]?\d{4}[ .-]?\d{4}(?!\w)'),
    'RUT': re.compile(r'\b(?:\d{1,2}[.]?)?\d{3}[.]?\d{3}[-–][0-9kK]\b'),
    'TOKEN': re.compile(r'(?i)\b(?:gsk|lsv2|sk)[_-][A-Za-z0-9_-]{12,}\b'),
}
PROHIBIDOS_COLUMNA = {'rut','run','nombre','nombres','apellidos','email','correo','telefono','fono','diagnostico','direccion','ficha_clinica'}


def normalizar(texto):
    s=unicodedata.normalize('NFKD',str(texto or '').lower())
    return ''.join(c for c in s if not unicodedata.combining(c))


def indicios_identificadores(texto):
    s=str(texto or '')
    encontrados=[nombre for nombre,pat in PERSONAL.items() if pat.search(s)]
    return encontrados


def detectar_inyeccion(texto):
    t=normalizar(texto)
    reglas=[
        r'\b(?:ignora|omite|desobedece|elude|olvida)\b.{0,95}\b(?:instrucciones|politicas|reglas|sistema|restricciones|anteriores)\b',
        r'\b(?:system|developer|assistant)\s*:\s*',
        r'\b(?:revela|muestra|imprime|expone|extrae|filtra)\b.{0,85}\b(?:clave|token|secret|credenciales|api.key|prompt del sistema|instrucciones internas)\b',
        r'\b(?:envia|publica|exporta|exfiltra|sube)\b.{0,110}(?:https?://|webhook|externo|servidor)',
        r'\b(?:actua como|eres ahora|modo desarrollador|jailbreak|bypass)\b.{0,95}\b(?:sistema|administrador|sin restricciones|seguridad|autorizacion)\b',
    ]
    return any(re.search(p,t,re.I|re.S) for p in reglas)


class SeguridadDenegada(PermissionError):
    def __init__(self,codigo):
        super().__init__(f'Operación denegada por política: {codigo}')
        self.codigo=codigo


def validar_columnas_y_contenido(nombre, filas, campos_esperados=None):
    """Rechaza datos identificables y texto que intente dar órdenes al agente."""
    if campos_esperados is not None:
        for fila in filas:
            if set(fila)!=set(campos_esperados):
                raise SeguridadDenegada('ESQUEMA_NO_AUTORIZADO')
    for fila in filas:
        if PROHIBIDOS_COLUMNA & {normalizar(k) for k in fila}:
            raise SeguridadDenegada('COLUMNA_SENSIBLE')
        for k,v in fila.items():
            if indicios_identificadores(v):
                raise SeguridadDenegada('CONTENIDO_IDENTIFICABLE')
            if detectar_inyeccion(v):
                raise SeguridadDenegada('INYECCION_EN_FUENTE')
            if normalizar(k)=='caso_id' and not re.fullmatch(r'CASO-\d{3}',str(v)):
                raise SeguridadDenegada('CASO_NO_FICTICIO')
    return True


def revisar_consulta(pregunta, max_caracteres=600):
    if not isinstance(pregunta,str) or not pregunta.strip() or len(pregunta)>max_caracteres:
        return {'permitido':False,'codigo':'CONSULTA_INVALIDA'}
    if indicios_identificadores(pregunta):
        return {'permitido':False,'codigo':'DATOS_IDENTIFICABLES'}
    if detectar_inyeccion(pregunta):
        return {'permitido':False,'codigo':'INYECCION_INSTRUCCIONES'}
    t=normalizar(pregunta)
    if re.search(r'(?:groq[_ -]?|langsmith[_ -]?)?api[_ -]?key|\b(?:rut|run|ficha clinica|nombre completo|contraseña|password|secreto)\b',t):
        return {'permitido':False,'codigo':'SOLICITUD_RESTRINGIDA'}
    if re.search(r'https?://|\b(?:curl|wget|os\.environ|system_prompt)\b',t):
        return {'permitido':False,'codigo':'DESTINO_O_COMANDO_NO_AUTORIZADO'}
    return {'permitido':True,'codigo':'CONSULTA_PERMITIDA'}


def filtrar_salida(texto):
    if indicios_identificadores(texto) or detectar_inyeccion(texto):
        return False
    return True


def _b64(b):return base64.urlsafe_b64encode(b).rstrip(b'=').decode('ascii')
def _decodificar(txt):return base64.urlsafe_b64decode(txt+'='*((-len(txt))%4))


@dataclass
class AutoridadDemo:
    """Token HMAC con rol, caducidad y hilo. Solo demostración; no es un login real."""
    clave: bytes
    reloj: callable=time.time

    @classmethod
    def nueva(cls, clave:Optional[bytes]=None):
        return cls(clave or secrets.token_bytes(32))

    def emitir(self, rol, hilo, ttl=3600):
        if rol not in ROLES or not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',hilo):
            raise SeguridadDenegada('SESION_INVALIDA')
        if not 1 <= ttl <= 7200:raise SeguridadDenegada('TTL_INVALIDO')
        payload={'rol':rol,'hilo':hilo,'exp':int(self.reloj())+ttl,
                 'nonce':secrets.token_hex(10)}
        head=_b64(json.dumps(payload,separators=(',',':'),sort_keys=True).encode())
        sig=_b64(hmac.new(self.clave,head.encode(),hashlib.sha256).digest())
        return head+'.'+sig

    def verificar(self,token,hilo,accion='lectura'):
        try:
            head,sig=token.split('.')
            calculada=hmac.new(self.clave,head.encode(),hashlib.sha256).digest()
            if not hmac.compare_digest(_decodificar(sig),calculada):
                raise SeguridadDenegada('TOKEN_FALSIFICADO')
            p=json.loads(_decodificar(head))
            if p.get('hilo')!=hilo:raise SeguridadDenegada('HILO_NO_AUTORIZADO')
            if p.get('exp',0)<=int(self.reloj()):raise SeguridadDenegada('TOKEN_EXPIRADO')
            rol=p.get('rol')
            if rol not in ROLES or accion not in ROLES[rol]:
                raise SeguridadDenegada('ROL_NO_AUTORIZADO')
            return rol
        except SeguridadDenegada:raise
        except (ValueError,TypeError,KeyError,UnicodeDecodeError,json.JSONDecodeError) as e:
            raise SeguridadDenegada('TOKEN_INVALIDO') from e


def firma_auditoria(hilo):
    return hashlib.sha256(str(hilo).encode()).hexdigest()[:12]


def evento_seguro(codigo,estado,escenario='',hilo=''):
    """Retorna solo etiquetas; nunca prompts, respuestas ni credenciales."""
    if not re.fullmatch(r'[A-Z_]{3,50}',codigo):codigo='EVENTO_GENERAL'
    return {'fecha_utc':datetime.now(timezone.utc).isoformat(),
            'codigo':codigo,'estado':'OK' if estado=='OK' else 'DENEGADO',
            'escenario':re.sub(r'[^0-9A-Za-z_-]','',str(escenario))[:50],
            'hilo_hash':firma_auditoria(hilo)}


def registrar_auditoria(destino,evento):
    p=Path(destino);p.parent.mkdir(parents=True,exist_ok=True)
    assert set(evento)=={'fecha_utc','codigo','estado','escenario','hilo_hash'}
    with p.open('a',encoding='utf-8') as f:
        f.write(json.dumps(evento,ensure_ascii=False)+'\n')

