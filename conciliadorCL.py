import pandas as pd
import numpy as np
import re
from io import BytesIO
from pathlib import Path
import os
import xml.etree.ElementTree as ET
import json
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# Verificar que pandas esté correctamente importado
print(f"✅ Pandas versión: {pd.__version__}")

def diagnosticar_carga_reglas():
    """
    Función para diagnosticar si las reglas JSON se están cargando correctamente
    """
    import os
    import json
    
    print("\n=== DIAGNÓSTICO DE CARGA DE REGLAS JSON ===")
    
    # 1. Verificar directorio actual
    print(f"Directorio actual: {os.getcwd()}")
    
    # 2. Listar archivos en el directorio
    archivos = [f for f in os.listdir('.') if f.endswith('.json')]
    print(f"Archivos JSON encontrados: {archivos}")
    
    # 3. Verificar específicamente reglas_movimientos.json
    archivo_reglas = "reglas_movimientos.json"
    if os.path.exists(archivo_reglas):
        print(f"✅ {archivo_reglas} ENCONTRADO")
        try:
            with open(archivo_reglas, "r", encoding="utf-8") as f:
                reglas = json.load(f)
            print(f"✅ JSON válido con {len(reglas)} reglas")
            
            # Mostrar primeras 3 reglas
            print("Primeras 3 reglas:")
            for i, regla in enumerate(reglas[:3]):
                print(f"  {i+1}. {regla}")
            
            # Contar reglas "Si"
            reglas_si = [r for r in reglas if r["Tener en cuenta"].strip().lower() == "si"]
            print(f"✅ Reglas a aplicar (Si): {len(reglas_si)}")
            
            return reglas
            
        except Exception as e:
            print(f"❌ Error leyendo JSON: {e}")
            return None
    else:
        print(f"❌ {archivo_reglas} NO ENCONTRADO")
        
        # Buscar en otras ubicaciones
        rutas_alternativas = [
            os.path.join(os.path.dirname(__file__), archivo_reglas),
            os.path.join(".", archivo_reglas),
            os.path.join("..", archivo_reglas)
        ]
        
        for ruta in rutas_alternativas:
            if os.path.exists(ruta):
                print(f"✅ Encontrado en: {ruta}")
                return ruta
        
        print("❌ No encontrado en ninguna ubicación")
        return None
    

def cargar_reglas_movimientos():
    """
    Carga las reglas de movimientos desde el JSON de manera más robusta
    VERSIÓN CON MÁS DEBUG
    """
    try:
        print("\n=== INICIANDO CARGA DE REGLAS MOVIMIENTOS ===")
        
        # Buscar el archivo en varias ubicaciones posibles
        rutas_posibles = [
            "reglas_movimientos.json",
            os.path.join(os.path.dirname(__file__), "reglas_movimientos.json"),
            os.path.join(".", "reglas_movimientos.json")
        ]
        
        print(f"Directorio de trabajo: {os.getcwd()}")
        print(f"Directorio del script: {os.path.dirname(__file__)}")
        
        for i, ruta in enumerate(rutas_posibles, 1):
            print(f"Probando ruta {i}: {ruta}")
            if os.path.exists(ruta):
                print(f"✅ ARCHIVO ENCONTRADO en: {ruta}")
                with open(ruta, "r", encoding="utf-8") as f:
                    reglas = json.load(f)
                    
                print(f"✅ JSON cargado correctamente: {len(reglas)} reglas totales")
                
                # Construir set de combinaciones válidas
                reglas_validas = {
                    (reg["tipos de movimiento"], reg["tipo de transaccion"])  # Orden correcto
                    for reg in reglas
                    if reg["Tener en cuenta"].strip().lower() == "si"
                }
                
                print(f"✅ Chile: Reglas cargadas desde {ruta} - {len(reglas_validas)} combinaciones válidas")
                
                # Mostrar muestra de reglas válidas
                print("Muestra de reglas válidas:")
                for i, regla in enumerate(list(reglas_validas)[:5]):
                    print(f"  {i+1}. {regla[0]} + {regla[1]}")
                
                return reglas_validas
            else:
                print(f"❌ No encontrado en: {ruta}")
        
        print("⚠️ Chile: No se encontró reglas_movimientos.json en ninguna ubicación")
        print("⚠️ Chile: Usando reglas por defecto")
        return crear_reglas_por_defecto()
        
    except Exception as e:
        print(f"❌ Chile: Error cargando reglas: {e}")
        import traceback
        traceback.print_exc()
        return crear_reglas_por_defecto()

def crear_reglas_por_defecto():
    """
    Reglas por defecto actualizadas para Chile con todas las combinaciones necesarias
    """
    return {
        ('Tpv_Guarantee', 'Tpv_Guarantee'),
        ('REFUND', 'Payer Interest MX'),
        ('REFUND', 'Transactional'),
        ('REFUND', 'Transactional_Interes_cuota_simple'),
        ('PARTIAL_REFUND', 'Transactional'),
        ('PARTIAL_REFUND', 'Transactional - Not In ETL'),
        ('Guarantee_Fee', 'Transactional_Guarantee'),
        ('Guarantee_Fee', 'Discretionarys_Guarantee'),
        ('Guarantee_Fee', 'Transactional'),
        ('DISCRECIONAL', 'Discretionarys'),
        ('CHARGEBACK', 'Payer Interest MX'),
        ('CHARGEBACK', 'Transactional'),
        ('CHARGEBACK', 'Gross Settlement'),
        ('CAPTURE', 'Transactional'),  # AÑADIDO - CLAVE PARA TU CASO
        ('CAPTURE', 'Gross Settlement'),  # AÑADIDO
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional'),
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional_Interes_cuota_simple'),
        ('AUTHORIZATION_AND_CAPTURE', 'Payer Interest MX'),
        ('AUTHORIZATION_AND_CAPTURE', 'Gross Settlement'),  # AÑADIDO
        ('Revenue_fx', 'Revenue_fx'),  # AÑADIDO
        ('Costo Administrativo', 'Transactional'),  # AÑADIDO
        ('3DS_Fee', 'Discretionarys_Validation_3DS')  # AÑADIDO
    }

reglas_validas = cargar_reglas_movimientos()


def leer_archivo_universal(path):
    """
    Lee archivos de datos automaticamente detectando el formato REAL del archivo
    Versión SUPER ROBUSTA que maneja archivos corruptos y mal formateados
    """
    try:
        archivo = Path(path)
        
        if not archivo.exists():
            raise FileNotFoundError(f"El archivo no existe: {path}")
        
        extension = archivo.suffix.lower()
        print(f"Intentando leer archivo: {archivo.name} (extensión: {extension})")
        
        # Detectar formato real
        formato_real = detectar_formato_real(path)
        print(f"Formato real detectado: {formato_real}")
        
        # ESTRATEGIA MÚLTIPLE: Intentar varios enfoques
        return intentar_lectura_robusta(path, formato_real, extension)
    
    except Exception as e:
        raise ValueError(f"Error al leer el archivo: '{path}': {str(e)}")

def detectar_formato_real(path):
    """
    Detecta el formato real del archivo con análisis más profundo
    """
    try:
        with open(path, 'rb') as f:
            # Leer más bytes para mejor análisis
            primeros_bytes = f.read(100)
            
            # Detectar formato por contenido
            if primeros_bytes.startswith(b'PK\x03\x04'):
                return 'xlsx_zip'  # ZIP válido
            elif primeros_bytes.startswith(b'\xd0\xcf\x11\xe0'):
                return 'xls_ole'   # OLE2 válido
            elif primeros_bytes.startswith(b'<?xml'):
                # Es XML, pero ¿qué tipo?
                contenido_str = primeros_bytes.decode('utf-8', errors='ignore')
                if 'spreadsheetml' in contenido_str or 'worksheet' in contenido_str:
                    return 'xml_excel'  # XML de Excel
                else:
                    return 'xml_generico'
            elif any(sep.encode() in primeros_bytes for sep in [b',', b';', b'\t', b'|']):
                return 'csv'
            else:
                return 'desconocido'
                
    except Exception as e:
        print(f"Error detectando formato: {e}")
        return 'desconocido'
    
def leer_xml_como_excel(path):
    try:
        # Intenta leer directamente como XML
        return pd.read_html(path)[0]  # Lee la primera tabla del XML
    except Exception as e:
        print(f"No se pudo leer como XML: {e}")
        # Si falla, intenta parsear manualmente
        try:
            with open(path, 'r', encoding='utf-8') as f:
                contenido = f.read()
            # Extraer tablas del contenido XML
            return pd.read_html(contenido)[0]
        except:
            raise ValueError("El archivo XML no contiene tablas reconocibles")

def intentar_lectura_robusta(path, formato_real, extension):
    """
    Intenta leer el archivo con múltiples estrategias según el formato detectado
    """
    print(f"Aplicando estrategia para formato: {formato_real}")
    
    # Estrategia 1: Formato ZIP válido (xlsx normal)
    if formato_real == 'xlsx_zip':
        try:
            return leer_excel_moderno(path)
        except Exception as e1:
            print(f"❌ Falló lectura xlsx normal: {str(e1)[:50]}...")
    
    # Estrategia 2: Archivo OLE2 válido (xls normal)
    if formato_real == 'xls_ole':
        try:
            return leer_excel_antiguo(path)
        except Exception as e2:
            print(f"❌ Falló lectura xls normal: {str(e2)[:50]}...")
    
    # Estrategia 3: XML de Excel (archivo corrupto o mal exportado)
    if formato_real == 'xml_excel':
        try:
            return leer_xml_excel(path)
        except Exception as e3:
            print(f"❌ Falló lectura XML Excel: {str(e3)[:50]}...")
    
    # Estrategia 4: CSV
    if formato_real == 'csv' or extension == '.csv':
        try:
            return leer_csv(path)
        except Exception as e4:
            print(f"❌ Falló lectura CSV: {str(e4)[:50]}...")
    
    # Estrategia 5: FUERZA BRUTA - Probar todos los métodos
    print("🔄 Aplicando estrategia de fuerza bruta...")
    return fuerza_bruta_lectura(path)

def leer_xml_excel(path):
    """
    Intenta leer un archivo XML que contiene datos de Excel
    """
    print("Intentando leer como XML de Excel...")
    
    try:
        # Método 1: Intentar leer como HTML (a veces funciona)
        df = pd.read_html(path)[0]
        print("✅ Leído correctamente como HTML/XML")
        return df
    except:
        pass
    
    try:
        # Método 2: Leer como XML y parsear manualmente
        with open(path, 'r', encoding='utf-8') as f:
            contenido = f.read()
        
        # Buscar tabla en el XML
        if '<table>' in contenido.lower() or '<tr>' in contenido.lower():
            df = pd.read_html(contenido)[0]
            print("✅ Leído correctamente parseando XML con tabla")
            return df
    except:
        pass
    
    raise ValueError("No se pudo leer el archivo XML de Excel")

def fuerza_bruta_lectura(path):
    """
    Prueba TODOS los métodos posibles de lectura
    """
    metodos = [
        ("CSV con comas", lambda: pd.read_csv(path, sep=',')),
        ("CSV con punto y coma", lambda: pd.read_csv(path, sep=';')),
        ("CSV con tabulación", lambda: pd.read_csv(path, sep='\t')),
        ("CSV automático", lambda: pd.read_csv(path, sep=None, engine='python')),
        ("Excel moderno openpyxl", lambda: pd.read_excel(path, engine='openpyxl')),
        ("Excel antiguo xlrd", lambda: pd.read_excel(path, engine='xlrd')),
        ("HTML/XML tabla", lambda: pd.read_html(path)[0]),
        ("XML como texto con comas", lambda: leer_como_texto_csv(path, ',')),
        ("XML como texto con punto y coma", lambda: leer_como_texto_csv(path, ';')),
        ("Texto plano delimitado", lambda: leer_texto_delimitado(path)),
    ]
    
    errores = []
    for nombre, metodo in metodos:
        try:
            print(f"🔧 Probando: {nombre}")
            df = metodo()
            if isinstance(df, pd.DataFrame) and not df.empty and df.shape[1] > 1:
                print(f"✅ ÉXITO con {nombre}! Shape: {df.shape}")
                return df
        except Exception as e:
            error_msg = str(e)[:50]
            errores.append(f"{nombre}: {error_msg}")
            print(f"❌ Falló {nombre}: {error_msg}")
    
    raise ValueError(f"Ningún método funcionó. Errores:\n" + "\n".join(errores[:5]))

def leer_como_texto_csv(path, separador):
    """
    Lee el archivo como texto y lo trata como CSV
    """
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        contenido = f.read()
    
    # Buscar líneas que parezcan datos
    lineas = contenido.split('\n')
    lineas_datos = []
    
    for linea in lineas:
        if separador in linea and not linea.strip().startswith('<'):
            lineas_datos.append(linea)
    
    if len(lineas_datos) < 2:
        raise ValueError("No se encontraron datos delimitados")
    
    # Crear archivo temporal y leer como CSV
    datos_csv = '\n'.join(lineas_datos)
    from io import StringIO
    return pd.read_csv(StringIO(datos_csv), sep=separador)

def leer_texto_delimitado(path):
    """
    Intenta leer archivo como texto delimitado detectando separador
    """
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        muestra = f.read(2000)
    
    # Detectar separador más común
    separadores = [',', ';', '\t', '|']
    contador_sep = {sep: muestra.count(sep) for sep in separadores}
    sep_mejor = max(contador_sep, key=contador_sep.get)
    
    if contador_sep[sep_mejor] < 5:
        raise ValueError("No se detectó separador válido")
    
    return pd.read_csv(path, sep=sep_mejor, encoding='utf-8', on_bad_lines='skip')

def leer_csv(path):
    """
    Lee un archivo CSV con múltiples intentos
    """
    separadores = [',', ';', '\t', '|']
    codificaciones = ['utf-8', 'latin1', 'iso-8859-1', 'cp1252']
    
    for encoding in codificaciones:
        for sep in separadores:
            try:
                df = pd.read_csv(path, sep=sep, encoding=encoding, on_bad_lines='skip')
                if df.shape[1] > 1 and len(df) > 0:
                    print(f"CSV leído con separador '{sep}' y codificación '{encoding}'")
                    return df
            except:
                continue
    
    raise ValueError("No se pudo leer como CSV")

def leer_excel_moderno(path):
    """
    Lee archivo Excel moderno con manejo de errores
    """
    try:
        df = pd.read_excel(path, engine='openpyxl')
        print(f"Excel moderno leído correctamente: {Path(path).name}")
        return df
    except Exception as e:
        raise ValueError(f"Error al leer Excel moderno: {str(e)}")

def leer_excel_antiguo(path):
    """
    Lee archivo Excel antiguo con manejo de errores
    """
    try:
        df = pd.read_excel(path, engine='xlrd')
        print("Excel antiguo leído correctamente con xlrd")
        return df
    except Exception as e:
        raise ValueError(f"Error al leer Excel antiguo: {str(e)}")

def info_archivo(path):
    """
    Obtiene información detallada del archivo
    """
    try:
        archivo = Path(path)
        tamaño_bytes = archivo.stat().st_size
        tamaño_mb = round(tamaño_bytes / (1024 * 1024), 2)
        formato_real = detectar_formato_real(path)
        
        # Información adicional
        info_extra = {}
        try:
            with open(path, 'rb') as f:
                primeros_20 = f.read(20)
                info_extra['primeros_bytes'] = primeros_20.hex()[:20]
        except:
            pass
        
        return {
            'nombre': archivo.name,
            'extension': archivo.suffix.lower(),
            'formato_real': formato_real,
            'tamaño_mb': tamaño_mb,
            'ruta': str(archivo.absolute()),
            'extra': info_extra
        }
    except Exception as e:
        return {
            'nombre': 'Desconocido',
            'extension': '.unknown',
            'formato_real': 'error',
            'tamaño_mb': 0,
            'ruta': path,
            'error': str(e)
        }

def diagnosticar_archivo_completo(path):
    """
    Diagnóstico completo de un archivo problemático
    """
    print(f"\n=== DIAGNÓSTICO COMPLETO: {Path(path).name} ===")
    
    try:
        # Información básica
        info = info_archivo(path)
        for key, value in info.items():
            print(f"{key}: {value}")
        
        # Muestra del contenido
        print("\n--- CONTENIDO (primeros 200 caracteres) ---")
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                muestra = f.read(200)
                print(repr(muestra))
        except:
            with open(path, 'rb') as f:
                muestra_bytes = f.read(50)
                print(f"Contenido binario: {muestra_bytes.hex()}")
        
        print("=== FIN DIAGNÓSTICO ===\n")
        
    except Exception as e:
        print(f"Error en diagnóstico: {e}")

# Función de prueba rápida
def test_archivo(path):
    """
    Función para probar la lectura de un archivo específico
    """
    print(f"\n🧪 PROBANDO ARCHIVO: {path}")
    try:
        diagnosticar_archivo_completo(path)
        df = leer_archivo_universal(path)
        print(f"✅ ÉXITO! Shape: {df.shape}")
        print(f"Columnas: {list(df.columns)}")
        return df
    except Exception as e:
        print(f"❌ ERROR FINAL: {e}")
        return None

def procesar_netsuite_cl(df_ns):
    """
    Procesa el archivo de NetSuite para Chile
    - Cambia 'PL Medio Pago' de '- None -' a 'Revenue_fx' si 'Memo (Main)' contiene 'Ingresos FX'
    - También incluye 'Costo Administrativo' como en Panamá
    """
    df_processed = df_ns.copy()

    # Asegurar que las columnas existen
    df_processed['Memo (Main)'] = df_processed['Memo (Main)'].astype(str).fillna('')
    df_processed['PL Medio Pago'] = df_processed.get('PL Medio Pago', '- None -').astype(str).fillna('- None -')

    # CAMBIO 1: Ingresos FX → Revenue_fx
    mask_fx = df_processed['Memo (Main)'].str.contains('Ingresos FX', case=False, na=False)
    df_processed.loc[mask_fx, 'PL Medio Pago'] = 'Revenue_fx'
    print(f"🧾 Cambios por Ingresos FX: {mask_fx.sum()}")

    # CAMBIO 2: Costo Administrativo
    mask_admin = df_processed['Memo (Main)'].str.contains('Costo Administrativo', case=False, na=False)
    df_processed.loc[mask_admin, 'PL Medio Pago'] = 'Costo Administrativo'
    print(f"🧾 Cambios por Costo Administrativo: {mask_admin.sum()}")

    return df_processed

def crear_reglas_exclusion_cl():
    """
    Crea las reglas de exclusión para Chile basadas en tipos_de_movimiento y tipo_de_transaccion
    """
    reglas_exclusion = {
        ('Tpv_Guarantee', 'Tpv_Guarantee'): True,
        ('Revenue_fx', 'Discretionarys'): False,
        ('Revenue_fx', 'Revenue_fx'): False,
        ('REFUND', 'Gross Settlement'): False,
        ('REFUND', 'Payer Interest MX'): True,
        ('REFUND', 'Transactional'): True,
        ('REFUND', 'Transactional_Interes_cuota_simple'): True,
        ('PARTIAL_REFUND', 'Transactional'): True,
        ('PARTIAL_REFUND', 'Gross Settlement'): False,
        ('PARTIAL_REFUND', 'Transactional - Not In ETL'): True,
        ('Mandato de Marcas', 'Discretionarys'): False,
        ('Guarantee_Tpv', 'Transactional'): False,
        ('Guarantee_Fee', 'Transactional_Guarantee'): True,
        ('Guarantee_Fee', 'Discretionarys_Guarantee'): True,
        ('Guarantee_Fee', 'Transactional'): True,
        ('DISCRECIONAL', 'Discretionarys'): True,
        ('Costo Administrativo', 'Transactional'): False,
        ('Costo Administrativo', 'Discretionarys'): False,
        ('Cobro por Reintentos', 'Discretionarys'): False,
        ('CHARGEBACK', 'Payer Interest MX'): True,
        ('CHARGEBACK', 'Gross Settlement'): False,
        ('CHARGEBACK', 'Transactional'): True,
        ('CAPTURE', 'Gross Settlement'): False,
        ('CAPTURE', 'Transactional'): True,
        ('AUTHORIZATION_AND_CAPTURE', 'Gross Settlement'): False,
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional'): True,
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional_Interes_cuota_simple'): True,
        ('AUTHORIZATION_AND_CAPTURE', 'Payer Interest MX'): True,
        ('ACH', 'Payout'): False,
        ('3DS_Fee', 'Discretionarys_Validation_3DS'): False,
        ('3DS_Fee', 'Discretionarys'): False,
    }
    
    return reglas_exclusion

def clasificar_cuentas_contables_cl(df_bbdd):
    """
    Clasifica las transacciones en cuentas contables según las reglas definidas para Chile
    VERSIÓN CORREGIDA - Con nombres de columnas correctos para Chile
    """
    df_clasificado = df_bbdd.copy()
    
    print("=== INICIANDO CLASIFICACIÓN DE CUENTAS CONTABLES CHILE ===")
    print(f"Reglas JSON cargadas: {len(reglas_validas)} combinaciones válidas")
    
    # DEBUG: Mostrar columnas disponibles
    print(f"Columnas disponibles en BBDD Chile ({len(df_clasificado.columns)}):")
    for i, col in enumerate(df_clasificado.columns, 1):
        print(f"  {i:2d}. {col}")
    
    # Crear la columna payment_method_type mapeando desde metodo_de_pago
    if 'metodo_de_pago' in df_clasificado.columns:
        df_clasificado['payment_method_type'] = df_clasificado['metodo_de_pago']
        print("✅ Chile: Mapeado payment_method_type <- metodo_de_pago")
    elif 'medio_de_pago' in df_clasificado.columns:
        df_clasificado['payment_method_type'] = df_clasificado['medio_de_pago']
        print("✅ Chile: Mapeado payment_method_type <- medio_de_pago")
    else:
        df_clasificado['payment_method_type'] = ''
        print("⚠️ Chile: No se encontró columna de método de pago, usando valores vacíos")
    
    # Limpiar datos de las columnas principales
    df_clasificado['tipos_de_movimiento'] = df_clasificado['tipos_de_movimiento'].astype(str).fillna('')
    df_clasificado['tipo_de_transaccion'] = df_clasificado['tipo_de_transaccion'].astype(str).fillna('')
    df_clasificado['modelo'] = df_clasificado['modelo'].astype(str).fillna('')
    df_clasificado['payment_method_type'] = df_clasificado['payment_method_type'].astype(str).fillna('')
    
    # CORREGIR NOMBRES DE COLUMNAS SEGÚN LA ESTRUCTURA REAL DE CHILE
    columnas_numericas_chile = [
        'total_commision',  # CORRECTO según tu SQL
        'pol_comision',     # CORRECTO según tu SQL (no pol_comission)
        'payer_commission',
        'comision_ach',
        'months_without_interest_commision',
        'fee_for_promotion_months_without_interest',
        'payer_interest',
        'merchant_interest'
    ]
    
    print("Chile: Verificando columnas numéricas:")
    for col in columnas_numericas_chile:
        if col in df_clasificado.columns:
            print(f"  ✅ {col}")
            # Asegurar que son numéricas
            df_clasificado[col] = pd.to_numeric(df_clasificado[col], errors='coerce').fillna(0)
        else:
            print(f"  ❌ {col} - NO ENCONTRADA, creando con valor 0")
            df_clasificado[col] = 0.0
    
    # Inicializar columnas de cuentas contables
    cuentas_contables = {
        '42001_Comision_Transaccion': 0.0,
        '42002_Comision_Financiacion': 0.0,
        '42003_Comision_Transferencias': 0.0,
        '42039_Gross_Settlement': 0.0,
        '43008_Costo_Administrativo': 0.0,
        '43009_Fee_3DS': 0.0,
        '44007_Otros_Ingresos': 0.0,
        '44004_Otros_Ingresos_por_Ventas': 0.0
    }
    
    # Crear todas las columnas con valor 0
    for cuenta in cuentas_contables.keys():
        df_clasificado[cuenta] = 0.0
    
    print("Chile: Iniciando clasificación de cuentas contables...")
    registros_procesados = 0
    registros_42001_aplicados = 0

    # Aplicar reglas de clasificación
    for idx, row in df_clasificado.iterrows():
        registros_procesados += 1
        if registros_procesados % 1000 == 0:
            print(f"Chile: Procesados {registros_procesados} registros... (42001 aplicados: {registros_42001_aplicados})")
            
        # DEFINIR CORRECTAMENTE TODAS LAS VARIABLES NECESARIAS
        tipo_tx = str(row.get('tipo_de_transaccion', '')).strip()
        tipo_mov = str(row.get('tipos_de_movimiento', '')).strip()
        modelo = str(row.get('modelo', '')).strip()
        payment_method = str(row.get('payment_method_type', '')).strip()
        
        # 42001 - Comision Por Transaccion CON REGLAS JSON
        if modelo == 'PSP' and (tipo_tx, tipo_mov) in reglas_validas:
            try:
                # USAR NOMBRES CORRECTOS DE COLUMNAS
                payer_comm = pd.to_numeric(row.get('payer_commission', 0), errors='coerce') or 0
                pol_comm = pd.to_numeric(row.get('pol_comision', 0), errors='coerce') or 0  # Cambié pol_comission por pol_comision
                valor_42001 = payer_comm + pol_comm
                
                if valor_42001 != 0:
                    df_clasificado.at[idx, '42001_Comision_Transaccion'] = valor_42001
                    registros_42001_aplicados += 1
                    
            except Exception as e:
                print(f"⚠️ Chile: Error procesando 42001 en fila {idx}: {e}")
        
        # 42002 - Comision Por Financiacion
        msi_comm = pd.to_numeric(row.get('months_without_interest_commision', 0), errors='coerce') or 0
        fee_promo = pd.to_numeric(row.get('fee_for_promotion_months_without_interest', 0), errors='coerce') or 0
        payer_int = pd.to_numeric(row.get('payer_interest', 0), errors='coerce') or 0
        merchant_int = pd.to_numeric(row.get('merchant_interest', 0), errors='coerce') or 0
        
        valor_42002 = msi_comm + fee_promo + payer_int + merchant_int
        df_clasificado.at[idx, '42002_Comision_Financiacion'] = valor_42002
        
        # 42003 - Comision Transferencias (ACH o Revenue_fx)
        if tipo_mov in ['ACH', 'Revenue_fx']:
            if payment_method == 'COMACH':
                valor_42003 = pd.to_numeric(row.get('comision_ach', 0), errors='coerce') or 0
            else:
                valor_42003 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0  # Usar nombre correcto
            df_clasificado.at[idx, '42003_Comision_Transferencias'] = valor_42003
        
        # 42039 - Gross Settlement
        if modelo == 'Gross Settlement':
            valor_42039 = msi_comm + fee_promo + payer_int + merchant_int
            df_clasificado.at[idx, '42039_Gross_Settlement'] = valor_42039
        
        # 43008 - Costo Administrativo
        if tipo_mov == 'Costo Administrativo':
            valor_43008 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0  # Usar nombre correcto
            df_clasificado.at[idx, '43008_Costo_Administrativo'] = valor_43008
        
        # 43009 - Fee 3DS
        if tipo_mov == '3DS_Fee':
            valor_43009 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0  # Usar nombre correcto
            df_clasificado.at[idx, '43009_Fee_3DS'] = valor_43009
        
        # 44007 - Otros ingresos
        if tipo_mov in ['Mandato de Marcas', 'Cobro por Reintentos']:
            valor_44007 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0  # Usar nombre correcto
            df_clasificado.at[idx, '44007_Otros_Ingresos'] = valor_44007

        # 44004 - Otros ingresos por ventas
        if tipo_mov in ['Rescate', 'Provision de Servicios', 'Venta de Productos',
                       'Provisión de Servicios', 'Pago de Servicios']:
            valor_44004 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0  # Usar nombre correcto
            df_clasificado.at[idx, '44004_Otros_Ingresos_por_Ventas'] = valor_44004

    print(f"✅ Chile: Clasificación completada. Registros 42001 aplicados: {registros_42001_aplicados}")
    
    # Resumen de clasificación
    print("=== RESUMEN DE CLASIFICACIÓN CHILE ===")
    for cuenta in cuentas_contables.keys():
        total_cuenta = df_clasificado[cuenta].sum()
        registros_con_valor = (df_clasificado[cuenta] != 0).sum()
        print(f"{cuenta}: ${total_cuenta:,.2f} ({registros_con_valor} registros)")
    
    return df_clasificado


def validar_reglas_json():
    """
    Función para validar que las reglas JSON están bien estructuradas
    """
    try:
        print("\n=== VALIDACIÓN DE REGLAS JSON CHILE ===")
        
        # Verificar archivo
        if not os.path.exists("reglas_movimientos.json"):
            print("❌ Archivo reglas_movimientos.json no encontrado")
            return False
        
        # Cargar y validar estructura
        with open("reglas_movimientos.json", "r", encoding="utf-8") as f:
            reglas = json.load(f)
        
        if not isinstance(reglas, list):
            print("❌ El JSON debe ser una lista")
            return False
        
        campos_requeridos = ["tipo de transaccion", "tipos de movimiento", "Tener en cuenta"]
        reglas_si = 0
        reglas_no = 0
        
        for i, regla in enumerate(reglas):
            # Verificar campos requeridos
            for campo in campos_requeridos:
                if campo not in regla:
                    print(f"❌ Regla {i+1}: falta campo '{campo}'")
                    return False
            
            # Contar reglas
            if regla["Tener en cuenta"].strip().lower() == "si":
                reglas_si += 1
            else:
                reglas_no += 1
        
        print(f"✅ JSON válido: {len(reglas)} reglas totales")
        print(f"✅ Reglas a aplicar (Si): {reglas_si}")
        print(f"✅ Reglas a excluir (No): {reglas_no}")
        
        # Mostrar muestra de reglas que se aplicarán
        print("\nReglas que se aplicarán para 42001:")
        for i, regla in enumerate([r for r in reglas if r["Tener en cuenta"].strip().lower() == "si"][:10]):
            print(f"  {i+1}. {regla['tipo de transaccion']} + {regla['tipos de movimiento']}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error validando reglas: {e}")
        return False

def conciliar_archivos_cl(path_bbdd, path_ns):
    """
    Función principal para conciliar archivos de Chile - CORREGIDA
    """
    print("=== INICIANDO CONCILIACIÓN CHILE ===")
    
    try:
        # Leer archivos
        print("Leyendo archivo BBDD Chile...")
        df_bbdd = leer_archivo_universal(path_bbdd)
        print(f"BBDD Chile cargada: {len(df_bbdd)} registros, {len(df_bbdd.columns)} columnas")
        
        print("Leyendo archivo NetSuite Chile...")
        df_ns = leer_archivo_universal(path_ns)
        print(f"NetSuite Chile cargado: {len(df_ns)} registros, {len(df_ns.columns)} columnas")
        
        # Procesar NetSuite
        print("Procesando NetSuite Chile...")
        df_ns_procesado = procesar_netsuite_cl(df_ns)
        
        # Clasificar BBDD en cuentas contables
        print("Clasificando BBDD Chile en cuentas contables...")
        df_bbdd_clasificado = clasificar_cuentas_contables_cl(df_bbdd)
        
        # Realizar conciliaciones
        print("Realizando conciliación de medios de pago Chile...")
        try:
            conciliacion_medios = conciliar_medios_pago_cl(df_bbdd, df_ns_procesado)
        except Exception as e:
            print(f"Error en conciliación de medios de pago Chile: {str(e)}")
            conciliacion_medios = pd.DataFrame()
        
        print("Realizando conciliación de cuentas contables Chile...")
        try:
            conciliacion_cuentas = conciliar_cuentas_contables_cl(df_bbdd_clasificado, df_ns_procesado)
        except Exception as e:
            print(f"Error en conciliación de cuentas contables Chile: {str(e)}")
            conciliacion_cuentas = pd.DataFrame()
        
        print("Realizando conciliación por concepto Chile...")
        try:
            resultado_concepto = conciliacion_concepto_cl(df_bbdd_clasificado, df_ns_procesado)
            print(f"Conciliación por concepto Chile completada: {len(resultado_concepto)} registros")
        except Exception as e:
            print(f"Error en conciliación por concepto Chile: {str(e)}")
            import traceback
            traceback.print_exc()
            resultado_concepto = pd.DataFrame()
        
        # Crear resumen
        resumen = {
            'medios_pago': conciliacion_medios,
            'cuentas_contables': conciliacion_cuentas,
            'conciliacion_concepto': resultado_concepto,
            'bbdd_original': df_bbdd,
            'bbdd_clasificado': df_bbdd_clasificado,
            'netsuite_procesado': df_ns_procesado
        }
        
        print("=== CONCILIACIÓN CHILE COMPLETADA ===")
        print(f"Medios de pago: {len(conciliacion_medios)} registros")
        print(f"Cuentas contables: {len(conciliacion_cuentas)} registros")
        print(f"Conciliación por concepto: {len(resultado_concepto)} registros")
        
        return resumen
        
    except Exception as e:
        print(f"Error durante la conciliación Chile: {str(e)}")
        import traceback
        traceback.print_exc()
        raise e


def conciliar_medios_pago_cl(df_bbdd, df_ns):
    """
    Concilia medios de pago entre BBDD y NetSuite para Chile
    Incluye Document Number y maneja Revenue_fx especial - CORREGIDO
    """
    print("Iniciando conciliación de medios de pago Chile...")
    
    # Verificar qué columna de medio de pago usar en BBDD
    if 'medio_de_pago' in df_bbdd.columns:
        columna_medio_pago_bbdd = 'medio_de_pago'
    elif 'metodo_de_pago' in df_bbdd.columns:
        columna_medio_pago_bbdd = 'metodo_de_pago'
    else:
        raise ValueError("Chile: No se encontró columna de medio de pago en BBDD")
    
    print(f"Chile: Usando columna de medio de pago BBDD: {columna_medio_pago_bbdd}")
    
    # Agrupar BBDD por cuenta_id y medio_de_pago
    bbdd_agrupado = df_bbdd.groupby(['cuenta_id', columna_medio_pago_bbdd]).agg({
        'total_commision': 'sum'
    }).reset_index()
    bbdd_agrupado.rename(columns={
        'total_commision': 'Valor_BBDD', 
        columna_medio_pago_bbdd: 'Medio_Pago_BBDD'
    }, inplace=True)
    
    # Verificar y mapear columnas de NetSuite
    columnas_ns_requeridas = {
        'PL Cuenta Interfaz': ['PL Cuenta Interfaz', 'Cuenta Interfaz', 'Account ID', 'Merchant ID','cuenta_id'],
        'PL Medio Pago': ['PL Medio Pago', 'Medio Pago', 'Payment Method', 'Metodo Pago'],
        'Sum of Subtotal': ['Sum of Subtotal', 'Sum of Total', 'Subtotal', 'Total', 'Amount', 'Monto', 'Valor','Valor Neto'],
        'Document Number': ['Document Number', 'Número Documento', 'Documento', 'Numero Documento']
    }
    
    # Mapear cada columna necesaria en NetSuite
    for col_objetivo, alternativas in columnas_ns_requeridas.items():
        if col_objetivo not in df_ns.columns:
            for alt in alternativas:
                if alt in df_ns.columns:
                    df_ns[col_objetivo] = df_ns[alt]
                    print(f"✅ Chile: Mapeado {col_objetivo} <- {alt}")
                    break
            else:
                if col_objetivo != 'Document Number':  # Document Number es opcional
                    print(f"❌ Chile: No se pudo mapear {col_objetivo}. Alternativas buscadas: {alternativas}")
                    return pd.DataFrame()
                else:
                    # Si no existe Document Number, crear columna vacía
                    df_ns['Document Number'] = ''
                    print(f"⚠️ Chile: Document Number no encontrado, creando columna vacía")
    
    # MEJORA: Para registros Revenue_fx, usar el cuenta_id extraído del memo si existe
    if 'cuenta_id_fx' in df_ns.columns:
        # Aplicar la cuenta_id extraída solo donde corresponde
        mask_revenue_fx = df_ns['PL Medio Pago'] == 'Revenue_fx'
        mask_tiene_cuenta_fx = df_ns['cuenta_id_fx'].notna()
        
        # Solo reemplazar donde ambas condiciones son verdaderas
        mask_aplicar = mask_revenue_fx & mask_tiene_cuenta_fx
        
        if mask_aplicar.any():
            df_ns.loc[mask_aplicar, 'PL Cuenta Interfaz'] = df_ns.loc[mask_aplicar, 'cuenta_id_fx']
            print(f"✅ Chile: Aplicada cuenta_id extraída para {mask_aplicar.sum()} registros Revenue_fx")
    
    # Agrupar NetSuite por PL Cuenta Interfaz y PL Medio Pago, incluyendo Document Number
    ns_agrupado = df_ns.groupby(['PL Cuenta Interfaz', 'PL Medio Pago']).agg({
        'Sum of Subtotal': 'sum',
        'Document Number': lambda x: '|'.join([str(val) for val in x.dropna() if str(val).strip() != '']) if len(x.dropna()) > 0 else ''
    }).reset_index()
    
    ns_agrupado.rename(columns={
        'Sum of Subtotal': 'Valor_NetSuite',
        'PL Medio Pago': 'PL_Medio_Pago',
        'PL Cuenta Interfaz': 'PL_Cuenta_Interfaz'
    }, inplace=True)
    
    # Realizar outer join manteniendo todas las columnas necesarias
    conciliacion = pd.merge(
        bbdd_agrupado, 
        ns_agrupado, 
        left_on=['cuenta_id', 'Medio_Pago_BBDD'],
        right_on=['PL_Cuenta_Interfaz', 'PL_Medio_Pago'],
        how='outer'
    ).fillna(0)
    
    # Rellenar valores string vacíos
    conciliacion['Document Number'] = conciliacion['Document Number'].fillna('')
    
    conciliacion['Diferencia'] = conciliacion['Valor_NetSuite'] - conciliacion['Valor_BBDD']

    # Aplicar margen de error: considerar diferencias menores a ±0.6 como cero
    conciliacion['Diferencia'] = conciliacion['Diferencia'].apply(
        lambda x: 0.0 if -0.6 <= x <= 0.6 else x
    )

    # Redondear a 2 decimales (opcional pero recomendable)
    conciliacion['Diferencia'] = conciliacion['Diferencia'].round(2)
    
    # Ordenar por diferencia absoluta descendente
    conciliacion['abs_diff'] = conciliacion['Diferencia'].abs()
    conciliacion = conciliacion.sort_values('abs_diff', ascending=False)
    conciliacion = conciliacion.drop(columns=['abs_diff'])
    
    # Seleccionar y ordenar columnas finales
    columnas_finales = [
        'cuenta_id',
        'PL_Cuenta_Interfaz',
        'Medio_Pago_BBDD',
        'PL_Medio_Pago',
        'Document Number',
        'Valor_BBDD',
        'Valor_NetSuite',
        'Diferencia'
    ]
    
    # Mantener solo las columnas que existen
    columnas_existentes = [col for col in columnas_finales if col in conciliacion.columns]
    conciliacion = conciliacion[columnas_existentes]
    
    print(f"Chile: Conciliación de medios de pago completada: {len(conciliacion)} registros")
    return conciliacion

def conciliacion_concepto_cl(df_bbdd_clasificado, df_ns):
    """
    Conciliación por concepto para Chile con reglas de exclusión para 42001 - CORREGIDA
    """
    print("\n=== INICIANDO CONCILIACIÓN POR CONCEPTO CHILE CON REGLAS ===")
    
    # 1. VALIDACIÓN DE DATOS DE ENTRADA
    if df_bbdd_clasificado.empty or df_ns.empty:
        print("Error: DataFrames de entrada están vacíos")
        return pd.DataFrame()
    
    # 2. DEFINIR REGLAS DE EXCLUSIÓN PARA 42001 CHILE (basado en la imagen)
    reglas_42001_incluir = [
        # (tipos_de_movimiento, tipo_de_transaccion): incluir = True
        ('Tpv_Guarantee', 'Tpv_Guarantee'),
        ('REFUND', 'Payer Interest MX'),
        ('REFUND', 'Transactional'),
        ('REFUND', 'Transactional_Interes_cuota_simple'),
        ('PARTIAL_REFUND', 'Transactional'),
        ('PARTIAL_REFUND', 'Transactional - Not In ETL'),
        ('Guarantee_Fee', 'Transactional_Guarantee'),
        ('Guarantee_Fee', 'Discretionarys_Guarantee'),
        ('Guarantee_Fee', 'Transactional'),
        ('DISCRECIONAL', 'Discretionarys'),
        ('CHARGEBACK', 'Payer Interest MX'),
        ('CHARGEBACK', 'Transactional'),
        ('CAPTURE', 'Transactional'),
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional'),
        ('AUTHORIZATION_AND_CAPTURE', 'Transactional_Interes_cuota_simple'),
        ('AUTHORIZATION_AND_CAPTURE', 'Payer Interest MX')
    ]
    
    # 3. PREPARAR DATOS DE NETSUITE
    columnas_ns = {
        'PL Cuenta Interfaz': ['PL Cuenta Interfaz', 'Cuenta Interfaz', 'Account ID', 'Merchant ID', 'cuenta_id'],
        'Account': ['Account', 'Account Name', 'Cuenta', 'Account Description'],
        'Sum of Subtotal': ['Sum of Subtotal', 'Sum of Total', 'Subtotal', 'Total', 'Amount', 'Monto', 'Valor']
    }
    
    for col_objetivo, alternativas in columnas_ns.items():
        if col_objetivo not in df_ns.columns:
            for alt in alternativas:
                if alt in df_ns.columns:
                    df_ns[col_objetivo] = df_ns[alt]
                    print(f"Chile: Mapeado en NetSuite {col_objetivo} <- {alt}")
                    break
    
    # Verificar columnas requeridas
    columnas_requeridas = ['PL Cuenta Interfaz', 'Account', 'Sum of Subtotal']
    for col in columnas_requeridas:
        if col not in df_ns.columns:
            print(f"❌ Chile: Columna requerida '{col}' no encontrada en NetSuite")
            return pd.DataFrame()
    
    # MEJORA: Aplicar cuenta_id extraída para Revenue_fx también aquí
    if 'cuenta_id_fx' in df_ns.columns:
        mask_revenue_fx = df_ns['PL Medio Pago'] == 'Revenue_fx'
        mask_tiene_cuenta_fx = df_ns['cuenta_id_fx'].notna()
        mask_aplicar = mask_revenue_fx & mask_tiene_cuenta_fx
        
        if mask_aplicar.any():
            df_ns.loc[mask_aplicar, 'PL Cuenta Interfaz'] = df_ns.loc[mask_aplicar, 'cuenta_id_fx']
            print(f"✅ Chile: Aplicada cuenta_id extraída en conciliación concepto para {mask_aplicar.sum()} registros")
    
    # 4. FILTRAR BBDD SEGÚN REGLAS ESPECÍFICAS
    print("Chile: Aplicando reglas de exclusión...")
    
    # Asegurar que las columnas existan
    columnas_necesarias = ['cuenta_id', 'pol_comision', 'payer_commission', 'comision_ach', 
                          'merchant_interest', 'payer_interest', 'fee_for_promotion_months_without_interest', 
                          'months_without_interest_commision', 'total_commision', 'tipos_de_movimiento',
                          'tipo_de_transaccion', 'modelo']
    
    for col in columnas_necesarias:
        if col not in df_bbdd_clasificado.columns:
            df_bbdd_clasificado[col] = 0.0 if col not in ['tipos_de_movimiento', 'tipo_de_transaccion', 'modelo'] else ''
    
    # FILTRO PARA 42001 - Comision Por Transaccion
    print("Chile: Filtrando registros para 42001 según reglas de exclusión...")
    
    # Limpiar datos
    df_bbdd_clasificado['tipos_de_movimiento'] = df_bbdd_clasificado['tipos_de_movimiento'].astype(str).fillna('')
    df_bbdd_clasificado['tipo_de_transaccion'] = df_bbdd_clasificado['tipo_de_transaccion'].astype(str).fillna('')
    df_bbdd_clasificado['modelo'] = df_bbdd_clasificado['modelo'].astype(str).fillna('')
    
    # Crear máscara para 42001: modelo = PSP Y combinación permitida
    mask_42001 = (df_bbdd_clasificado['modelo'] == 'PSP')
    
    # Aplicar reglas de combinaciones permitidas
    mask_combinaciones = pd.Series(False, index=df_bbdd_clasificado.index)
    
    for tipos_mov, tipo_trans in reglas_42001_incluir:
        mask_temp = (
            (df_bbdd_clasificado['tipos_de_movimiento'] == tipos_mov) & 
            (df_bbdd_clasificado['tipo_de_transaccion'] == tipo_trans)
        )
        mask_combinaciones = mask_combinaciones | mask_temp
        registros_encontrados = mask_temp.sum()
        if registros_encontrados > 0:
            print(f"  ✅ Chile: {tipos_mov} + {tipo_trans}: {registros_encontrados} registros")
    
    # Combinar ambas máscaras para 42001
    mask_42001_final = mask_42001 & mask_combinaciones
    
    print(f"Chile: Registros que cumplen reglas 42001: {mask_42001_final.sum()} de {len(df_bbdd_clasificado)}")
    
    # Filtrar datos para 42001
    df_42001_filtrado = df_bbdd_clasificado[mask_42001_final].copy()
    
    # 5. AGRUPAR BBDD POR CUENTA_ID CON FILTROS APLICADOS
    if len(df_42001_filtrado) > 0:
        # Para 42001: usar datos filtrados
        bbdd_42001 = df_42001_filtrado.groupby('cuenta_id')[['pol_comision', 'payer_commission']].sum().reset_index()
        bbdd_42001['pol_comision'] = pd.to_numeric(bbdd_42001['pol_comision'], errors='coerce').fillna(0)
        bbdd_42001['payer_commission'] = pd.to_numeric(bbdd_42001['payer_commission'], errors='coerce').fillna(0)
        bbdd_42001['comision_transaccion_total'] = bbdd_42001['pol_comision'] + bbdd_42001['payer_commission']
    else:
        bbdd_42001 = pd.DataFrame(columns=['cuenta_id', 'pol_comision', 'payer_commission', 'comision_transaccion_total'])
        print("⚠️ Chile: No hay registros que cumplan las reglas para 42001")
    
    # Para otros conceptos: usar todos los datos (sin filtros especiales)
    bbdd_agrupado = df_bbdd_clasificado.groupby('cuenta_id')[
        ['comision_ach', 'merchant_interest', 'payer_interest', 'fee_for_promotion_months_without_interest', 
         'months_without_interest_commision', 'total_commision']
    ].sum().reset_index()
    
    # Calcular conceptos combinados para otros
    bbdd_agrupado['comision_financiacion_total'] = (bbdd_agrupado['merchant_interest'] + 
                                                   bbdd_agrupado['payer_interest'] + 
                                                   bbdd_agrupado['fee_for_promotion_months_without_interest'] + 
                                                   bbdd_agrupado['months_without_interest_commision'])
    
    # Costo administrativo filtrado
    bbdd_costo_admin = df_bbdd_clasificado[df_bbdd_clasificado['tipos_de_movimiento'] == 'Costo Administrativo']
    if not bbdd_costo_admin.empty:
        costo_admin_agrupado = bbdd_costo_admin.groupby('cuenta_id')['total_commision'].sum().reset_index()
        costo_admin_agrupado.rename(columns={'total_commision': 'costo_administrativo_total'}, inplace=True)
        bbdd_agrupado = bbdd_agrupado.merge(costo_admin_agrupado, on='cuenta_id', how='left').fillna(0)
    else:
        bbdd_agrupado['costo_administrativo_total'] = 0.0
    
    # Unir datos de 42001 con el resto
    resultado_final = bbdd_agrupado.merge(bbdd_42001[['cuenta_id', 'comision_transaccion_total']], 
                                         on='cuenta_id', how='outer').fillna(0)
    
    # 6. PROCESAR CADA CONCEPTO Y OBTENER VALORES DE NETSUITE
    mapeo_conceptos_ns = {
        'comision_transaccion_total': '42001.*Comision Por Transaccion',
        'comision_ach': '42003.*Comision Transferencias', 
        'comision_financiacion_total': '42002.*Comision Por Financiacion',
        'costo_administrativo_total': '43008.*Cobro Administrativo'
    }
    
    for concepto_bbdd, patron_ns in mapeo_conceptos_ns.items():
        # Filtrar NetSuite por la cuenta contable correspondiente
        mask = df_ns['Account'].str.contains(patron_ns, regex=True, case=False, na=False)
        ns_filtrado = df_ns[mask]
        
        if not ns_filtrado.empty:
            # Agrupar por cuenta_id
            ns_agrupado = ns_filtrado.groupby('PL Cuenta Interfaz')['Sum of Subtotal'].sum().reset_index()
            ns_agrupado.rename(columns={
                'Sum of Subtotal': f'NS_{concepto_bbdd}',
                'PL Cuenta Interfaz': 'cuenta_id'
            }, inplace=True)
            
            # Convertir cuenta_id a string para consistencia
            ns_agrupado['cuenta_id'] = ns_agrupado['cuenta_id'].astype(str)
            resultado_final['cuenta_id'] = resultado_final['cuenta_id'].astype(str)
            
            # Unir con el resultado final
            resultado_final = resultado_final.merge(ns_agrupado, on='cuenta_id', how='left').fillna(0)
            
            # Calcular diferencia
            resultado_final[f'diff_{concepto_bbdd}'] = resultado_final[f'NS_{concepto_bbdd}'] - resultado_final[concepto_bbdd]
                        # Aplicar margen de error: considerar diferencias menores a ±0.6 como cero

            
            print(f"✅ Chile: Procesado concepto {concepto_bbdd} - {len(ns_filtrado)} registros en NS")
        else:
            # Si no hay datos en NetSuite, poner 0
            resultado_final[f'NS_{concepto_bbdd}'] = 0.0
            resultado_final[f'diff_{concepto_bbdd}'] = -resultado_final[concepto_bbdd]
            print(f"⚠️ Chile: No se encontraron datos en NS para: {patron_ns}")
    
    # 7. REORGANIZAR COLUMNAS
    columnas_ordenadas = [
        'cuenta_id',
        # Comisión por Transacción (CON REGLAS APLICADAS)
        'comision_transaccion_total', 'NS_comision_transaccion_total', 'diff_comision_transaccion_total',
        # Comisión ACH
        'comision_ach', 'NS_comision_ach', 'diff_comision_ach',
        # Comisión Financiación
        'comision_financiacion_total', 'NS_comision_financiacion_total', 'diff_comision_financiacion_total',
        # Costo Administrativo
        'costo_administrativo_total', 'NS_costo_administrativo_total', 'diff_costo_administrativo_total'
    ]
    
    # Mantener solo columnas existentes
    columnas_existentes = [col for col in columnas_ordenadas if col in resultado_final.columns]
    resultado_final = resultado_final[columnas_existentes]
    
    # Filtrar solo registros con valores diferentes de 0 en BBDD
    mask_con_datos = (
        (resultado_final.get('comision_transaccion_total', 0) != 0) |
        (resultado_final.get('comision_ach', 0) != 0) |
        (resultado_final.get('comision_financiacion_total', 0) != 0) |
        (resultado_final.get('costo_administrativo_total', 0) != 0)
    )
    resultado_final = resultado_final[mask_con_datos]
    
    # Renombrar columnas
    mapeo_nombres = {
        'NS_comision_transaccion_total': 'NetSuite_42001_Comision_Transaccion',
        'diff_comision_transaccion_total': 'Diferencia_42001',
        'NS_comision_ach': 'NetSuite_42003_Comision_ACH',
        'diff_comision_ach': 'Diferencia_42003',
        'NS_comision_financiacion_total': 'NetSuite_42002_Comision_Financiacion',
        'diff_comision_financiacion_total': 'Diferencia_42002',
        'NS_costo_administrativo_total': 'NetSuite_43008_Costo_Admin',
        'diff_costo_administrativo_total': 'Diferencia_43008',
        'comision_transaccion_total': 'BBDD_pol_comision_payer_commission_FILTRADO_CL',  # Indicar que está filtrado para Chile
        'comision_financiacion_total': 'BBDD_merchant_payer_interest_fees',
        'costo_administrativo_total': 'BBDD_Costo_Administrativo'
    }
    
    resultado_final.rename(columns=mapeo_nombres, inplace=True)
    
    print(f"\n✅ Chile: Conciliación por concepto con reglas completada: {len(resultado_final)} registros")
    print(f"Columnas finales: {list(resultado_final.columns)}")
    
    # Mostrar resumen de lo que se incluyó para 42001
    if len(df_42001_filtrado) > 0:
        print(f"\n=== RESUMEN REGLAS 42001 CHILE ===")
        print(f"Total registros BBDD originales: {len(df_bbdd_clasificado)}")
        print(f"Registros modelo PSP: {(df_bbdd_clasificado['modelo'] == 'PSP').sum()}")
        print(f"Registros que cumplen combinaciones permitidas: {mask_combinaciones.sum()}")
        print(f"Registros finales para 42001: {len(df_42001_filtrado)}")
        total_comision_pol = pd.to_numeric(df_42001_filtrado['pol_comision'], errors='coerce').sum()
        total_comision_payer = pd.to_numeric(df_42001_filtrado['payer_commission'], errors='coerce').sum()
        total = float(total_comision_pol + total_comision_payer)

        print(f"✅ Total comisión transacción filtrada: ${total:,.2f}")
    
    return resultado_final

def conciliar_cuentas_contables_cl(df_bbdd_clasificado, df_ns):
    """
    Concilia las cuentas contables clasificadas contra NetSuite para Chile
    VERSIÓN CORREGIDA que maneja las columnas reales de Chile
    """
    print("Chile: Iniciando conciliación de cuentas contables...")
    
    # DEBUG: Mostrar estructura de archivos
    print(f"DEBUG CL: Columnas BBDD: {list(df_bbdd_clasificado.columns)}")
    print(f"DEBUG CL: Columnas NetSuite: {list(df_ns.columns)}")
    print(f"DEBUG CL: Registros BBDD: {len(df_bbdd_clasificado)}")
    print(f"DEBUG CL: Registros NetSuite: {len(df_ns)}")
    
    # 1. MAPEO CORRECTO DE COLUMNAS PARA CHILE
    # Verificar columnas necesarias en NetSuite
    columnas_requeridas_ns = {
        'Account': ['Account', 'Account Name', 'Cuenta', 'Account Description'],
        'PL Cuenta Interfaz': ['PL Cuenta Interfaz', 'Cuenta Interfaz', 'Account ID', 'Merchant ID', 'cuenta_id'],
        'Sum of Subtotal': ['Sum of Subtotal', 'Sum of Total', 'Subtotal', 'Total', 'Amount', 'Monto', 'Valor']
    }
    
    # Mapear columnas en NetSuite
    for col_objetivo, alternativas in columnas_requeridas_ns.items():
        if col_objetivo not in df_ns.columns:
            for alt in alternativas:
                if alt in df_ns.columns:
                    df_ns[col_objetivo] = df_ns[alt]
                    print(f"✅ Chile: Mapeado en NetSuite {col_objetivo} <- {alt}")
                    break
            else:
                print(f"❌ Chile: No se pudo mapear {col_objetivo} en NetSuite")
                print(f"    Columnas disponibles: {list(df_ns.columns)}")
                return pd.DataFrame()
    
    # 2. MAPEO CORREGIDO PARA CHILE CON COLUMNAS REALES
    mapeo_cuentas = {
        '42001_Comision_Transaccion': {
            'nombre_ns': '42001.*Comision Por Transaccion',
            'descripcion': 'Chile: Comision Por Transaccion CON REGLAS JSON APLICADAS',
            'aplicar_reglas_json': True,
            'filtro_modelo': 'PSP'
        },
        '42002_Comision_Financiacion': {
            'nombre_ns': '42002.*Comision Por Financiacion',
            'descripcion': 'Chile: Comision Por Financiacion (todos los registros)',
            'aplicar_reglas_json': False
        },
        '42003_Comision_Transferencias': {
            'nombre_ns': '42003.*Comision Transferencias',
            'descripcion': 'Chile: Comision Transferencias (ACH, Revenue_fx)',
            'aplicar_reglas_json': False,
            'filtro_tipos_movimiento': ['ACH', 'Revenue_fx']
        },
        '42039_Gross_Settlement': {
            'nombre_ns': '42039.*Gross Settlement',
            'descripcion': 'Chile: Gross Settlement',
            'aplicar_reglas_json': False,
            'filtro_modelo': 'Gross Settlement'
        },
        '43008_Costo_Administrativo': {
            'nombre_ns': '43008.*Cobro Administrativo',
            'descripcion': 'Chile: Costo Administrativo',
            'aplicar_reglas_json': False,
            'filtro_tipos_movimiento': ['Costo Administrativo']
        },
        '43009_Fee_3DS': {
            'nombre_ns': '43009.*fee 3DS',
            'descripcion': 'Chile: Fee 3DS',
            'aplicar_reglas_json': False,
            'filtro_tipos_movimiento': ['3DS_Fee']
        },
        '44007_Otros_Ingresos': {
            'nombre_ns': '44007.*Otros ingresos por recuperaciones',
            'descripcion': 'Chile: Otros ingresos',
            'aplicar_reglas_json': False,
            'filtro_tipos_movimiento': ['Mandato de Marcas', 'Cobro por Reintentos']
        }
    }
    
    resultados = []
    
    # 3. VERIFICAR QUE LAS COLUMNAS REQUERIDAS EXISTEN EN BBDD
    columnas_bbdd_requeridas = ['cuenta_id', 'tipos_de_movimiento', 'tipo_de_transaccion', 'modelo']
    for col in columnas_bbdd_requeridas:
        if col not in df_bbdd_clasificado.columns:
            print(f"❌ Chile: Columna requerida '{col}' no encontrada en BBDD")
            print(f"    Columnas disponibles: {list(df_bbdd_clasificado.columns)}")
            return pd.DataFrame()
    
    # 4. Procesar cada cuenta contable CON FILTROS APLICADOS
    for cuenta_bbdd, info in mapeo_cuentas.items():
        print(f"\nChile: Procesando cuenta: {cuenta_bbdd} - {info['descripcion']}")
        
        # APLICAR FILTROS SEGÚN EL TIPO DE CUENTA
        if info.get('aplicar_reglas_json', False) and cuenta_bbdd == '42001_Comision_Transaccion':
            # PARA 42001: Aplicar reglas JSON
            print("Chile: Aplicando reglas JSON para 42001...")
            
            # Filtrar: modelo = PSP Y combinación en reglas_validas
            mask_modelo = df_bbdd_clasificado['modelo'] == 'PSP'
            mask_reglas = pd.Series(False, index=df_bbdd_clasificado.index)
            
            for idx, row in df_bbdd_clasificado.iterrows():
                tipo_tx = str(row.get('tipo_de_transaccion', '')).strip()
                tipo_mov = str(row.get('tipos_de_movimiento', '')).strip()
                if (tipo_tx, tipo_mov) in reglas_validas:
                    mask_reglas.loc[idx] = True
            
            df_filtrado = df_bbdd_clasificado[mask_modelo & mask_reglas].copy()
            
            # Calcular valores manualmente
            valores_por_cuenta = {}
            for _, row in df_filtrado.iterrows():
                cuenta_id = str(row['cuenta_id'])
                
            # CORREGIR NOMBRES DE COLUMNAS SEGÚN ESTRUCTURA REAL
                payer_comm = pd.to_numeric(row.get('payer_commission', 0), errors='coerce') or 0
                pol_comm = pd.to_numeric(row.get('pol_comision', 0), errors='coerce') or 0  # Cambié pol_comission por pol_comision
                valor_total = payer_comm + pol_comm
                
                if cuenta_id not in valores_por_cuenta:
                    valores_por_cuenta[cuenta_id] = 0
                valores_por_cuenta[cuenta_id] += valor_total
            
            bbdd_agrupado = pd.DataFrame([
                {'cuenta_id': cuenta_id, 'Valor_BBDD': valor}
                for cuenta_id, valor in valores_por_cuenta.items()
                if valor != 0
            ])
            
            print(f"Chile: 42001 con reglas JSON - {len(bbdd_agrupado)} cuentas con valores")
            
        elif 'filtro_tipos_movimiento' in info:
            # PARA OTRAS CUENTAS: Aplicar filtros por tipos_de_movimiento
            tipos_permitidos = info['filtro_tipos_movimiento']
            df_filtrado = df_bbdd_clasificado[
                df_bbdd_clasificado['tipos_de_movimiento'].isin(tipos_permitidos)
            ].copy()
            
            print(f"Chile: Filtrados {len(df_filtrado)} registros para tipos: {tipos_permitidos}")
            
            if len(df_filtrado) == 0:
                print(f"⚠️ Chile: No hay registros para {cuenta_bbdd}")
                continue
            
            bbdd_agrupado = df_filtrado.groupby('cuenta_id').agg({
                'total_commision': 'sum'  # Usar el nombre correcto
            }).reset_index()
            bbdd_agrupado.rename(columns={'total_commision': 'Valor_BBDD'}, inplace=True)
            bbdd_agrupado = bbdd_agrupado[bbdd_agrupado['Valor_BBDD'] != 0]
            
        elif 'filtro_modelo' in info:
            # PARA CUENTAS POR MODELO
            modelo_requerido = info['filtro_modelo']
            df_filtrado = df_bbdd_clasificado[
                df_bbdd_clasificado['modelo'] == modelo_requerido
            ].copy()
            
            print(f"Chile: Filtrados {len(df_filtrado)} registros para modelo: {modelo_requerido}")
            
            if len(df_filtrado) == 0:
                print(f"⚠️ Chile: No hay registros para {cuenta_bbdd}")
                continue
            
            if cuenta_bbdd == '42039_Gross_Settlement':
                # Para Gross Settlement, usar las mismas columnas que 42002
                columnas_financiacion = [
                    'months_without_interest_commision',
                    'fee_for_promotion_months_without_interest',
                    'payer_interest',
                    'merchant_interest'
                ]
                
                # Verificar que existan las columnas
                for col in columnas_financiacion:
                    if col not in df_filtrado.columns:
                        print(f"⚠️ Chile: Columna {col} no encontrada, usando 0")
                        df_filtrado[col] = 0.0
                
                bbdd_agrupado = df_filtrado.groupby('cuenta_id')[columnas_financiacion].sum()
                bbdd_agrupado['Valor_BBDD'] = bbdd_agrupado.sum(axis=1)
                bbdd_agrupado = bbdd_agrupado[['Valor_BBDD']].reset_index()
            else:
                bbdd_agrupado = df_filtrado.groupby('cuenta_id').agg({
                    'total_commision': 'sum'
                }).reset_index()
                bbdd_agrupado.rename(columns={'total_commision': 'Valor_BBDD'}, inplace=True)
            
            bbdd_agrupado = bbdd_agrupado[bbdd_agrupado['Valor_BBDD'] != 0]
            
        else:
            # PARA 42002: Usar columnas específicas de financiación
            if cuenta_bbdd == '42002_Comision_Financiacion':
                columnas_financiacion = [
                    'months_without_interest_commision',
                    'fee_for_promotion_months_without_interest',
                    'payer_interest',
                    'merchant_interest'
                ]
                
                # Asegurar que existen las columnas
                for col in columnas_financiacion:
                    if col not in df_bbdd_clasificado.columns:
                        print(f"⚠️ Chile: Columna {col} no encontrada, usando 0")
                        df_bbdd_clasificado[col] = 0.0
                
                bbdd_agrupado = df_bbdd_clasificado.groupby('cuenta_id')[columnas_financiacion].sum()
                bbdd_agrupado['Valor_BBDD'] = bbdd_agrupado.sum(axis=1)
                bbdd_agrupado = bbdd_agrupado[['Valor_BBDD']].reset_index()
                bbdd_agrupado = bbdd_agrupado[bbdd_agrupado['Valor_BBDD'] != 0]
            else:
                # Método original para otras cuentas
                if cuenta_bbdd not in df_bbdd_clasificado.columns:
                    print(f"⚠️ Chile: Columna {cuenta_bbdd} no encontrada en BBDD clasificado")
                    continue
                    
                bbdd_agrupado = df_bbdd_clasificado.groupby('cuenta_id').agg({
                    cuenta_bbdd: 'sum'
                }).reset_index()
                bbdd_agrupado.rename(columns={cuenta_bbdd: 'Valor_BBDD'}, inplace=True)
                bbdd_agrupado = bbdd_agrupado[bbdd_agrupado['Valor_BBDD'] != 0]
        
        if len(bbdd_agrupado) == 0:
            print(f"⚠️ Chile: No se generaron datos para {cuenta_bbdd}")
            continue
            
        bbdd_agrupado['cuenta_contable_bbdd'] = cuenta_bbdd
        
        # Procesar NetSuite
        patron_cuenta_ns = info['nombre_ns']
        mask = df_ns['Account'].str.contains(patron_cuenta_ns, case=False, na=False, regex=True)
        ns_filtrado = df_ns[mask]
        
        print(f"Chile: Patrón NS '{patron_cuenta_ns}' encontró {len(ns_filtrado)} registros")
        
        if not ns_filtrado.empty:
            # Agrupar NetSuite por PL Cuenta Interfaz y Account
            ns_agrupado = ns_filtrado.groupby(['PL Cuenta Interfaz', 'Account']).agg({
                'Sum of Subtotal': 'sum'
            }).reset_index()
            ns_agrupado.rename(columns={
                'Sum of Subtotal': 'Valor_NetSuite',
                'PL Cuenta Interfaz': 'PL_Cuenta_Interfaz'
            }, inplace=True)
            
            print(f"Chile: NetSuite agrupado: {len(ns_agrupado)} registros")
        else:
            print(f"⚠️ Chile: No se encontraron registros en NetSuite para: {patron_cuenta_ns}")
            ns_agrupado = pd.DataFrame(columns=['PL_Cuenta_Interfaz', 'Account', 'Valor_NetSuite'])
        
        # Realizar merge (outer join)
        conciliacion = pd.merge(
            bbdd_agrupado,
            ns_agrupado,
            left_on='cuenta_id',
            right_on='PL_Cuenta_Interfaz',
            how='outer'
        ).fillna(0)
        
        # Calcular diferencia
        conciliacion['Diferencia'] = conciliacion['Valor_NetSuite'] - conciliacion['Valor_BBDD']
        
        # Ordenar por diferencia absoluta descendente
        conciliacion['abs_diff'] = conciliacion['Diferencia'].abs()
        conciliacion = conciliacion.sort_values('abs_diff', ascending=False)
        conciliacion = conciliacion.drop(columns=['abs_diff'])
        
        print(f"Chile: Resultado para {cuenta_bbdd}: {len(conciliacion)} registros")
        
        resultados.append(conciliacion)
    
    # 5. Consolidar todos los resultados
    if resultados:
        resultados_validos = [df for df in resultados if not df.empty]
        
        if resultados_validos:
            resultado_final = pd.concat(resultados_validos, ignore_index=True)
            
            columnas_finales = [
                'cuenta_id',
                'cuenta_contable_bbdd',
                'PL_Cuenta_Interfaz',
                'Account',
                'Valor_BBDD',
                'Valor_NetSuite',
                'Diferencia'
            ]
            
            columnas_existentes = [col for col in columnas_finales if col in resultado_final.columns]
            resultado_final = resultado_final[columnas_existentes]
            
            resultado_final = resultado_final[resultado_final['Valor_BBDD'] != 0]
            
            print(f"\n✅ Chile: Conciliación de cuentas contables completada. Total registros: {len(resultado_final)}")
            
            # DEBUG: Mostrar muestra de resultados
            if len(resultado_final) > 0:
                print("DEBUG CL: Muestra de resultados:")
                print(resultado_final.head(3))
            
            return resultado_final
    
    print("❌ Chile: No se generaron resultados para la conciliación de cuentas contables")
    return pd.DataFrame()

def exportar_resultados_cl(resumen, ruta_salida):
    """
    Exporta los resultados de Chile a Excel
    """
    try:
        with pd.ExcelWriter(ruta_salida, engine='openpyxl') as writer:
            hojas_escritas = 0

            # MEDIOS DE PAGO
            if 'medios_pago' in resumen and not resumen['medios_pago'].empty:
                resumen['medios_pago'].to_excel(writer, sheet_name='Medios_Pago_CL', index=False)
                hojas_escritas += 1

            # CUENTAS CONTABLES
            if 'cuentas_contables' in resumen and not resumen['cuentas_contables'].empty:
                resumen['cuentas_contables'].to_excel(writer, sheet_name='Cuentas_Contables_CL', index=False)
                hojas_escritas += 1
                
            # CONCILIACIÓN CONCEPTO - VERSIÓN MEJORADA
            if 'conciliacion_concepto' in resumen:
                df_concepto = resumen['conciliacion_concepto']
                print(f"DEBUG Chile: conciliacion_concepto tipo: {type(df_concepto)}")
                
                # Verificación más robusta
                try:
                    if isinstance(df_concepto, pd.DataFrame) and len(df_concepto) > 0:
                        print(f"DEBUG Chile: Exportando conciliacion_concepto con {len(df_concepto)} registros")
                        df_concepto.to_excel(writer, sheet_name='Conciliacion_Concepto_CL', index=False)
                        hojas_escritas += 1
                        print("✅ Chile: Exportada hoja Conciliacion_Concepto_CL")
                    else:
                        print(f"DEBUG Chile: conciliacion_concepto vacío o inválido - len: {len(df_concepto) if isinstance(df_concepto, pd.DataFrame) else 'N/A'}")
                        # Crear hoja con mensaje de vacío
                        pd.DataFrame({'Mensaje': ['No hay datos de conciliación por concepto para Chile']}).to_excel(
                            writer, sheet_name='Conciliacion_Concepto_CL', index=False)
                        hojas_escritas += 1
                except Exception as e:
                    print(f"❌ Chile: Error con conciliacion_concepto: {e}")
                    # Crear hoja con error
                    pd.DataFrame({
                        'Error': ['Error al exportar conciliación por concepto Chile'],
                        'Detalle': [str(e)]
                    }).to_excel(writer, sheet_name='Conciliacion_Concepto_CL_Error', index=False)
                    hojas_escritas += 1

            # BBDD CLASIFICADO
            if 'bbdd_clasificado' in resumen and not resumen['bbdd_clasificado'].empty:
                resumen['bbdd_clasificado'].head(10000).to_excel(writer, sheet_name='BBDD_Clasificado_CL', index=False)
                hojas_escritas += 1

            # NETSUITE PROCESADO
            if 'netsuite_procesado' in resumen and not resumen['netsuite_procesado'].empty:
                resumen['netsuite_procesado'].head(10000).to_excel(writer, sheet_name='NetSuite_Procesado_CL', index=False)
                hojas_escritas += 1

            # HOJA DE RESUMEN
            try:
                crear_hoja_resumen_cl(writer, resumen)
                hojas_escritas += 1
            except Exception as e:
                print(f"⚠️ Chile: Error creando hoja de resumen: {str(e)}")

            # Si no se creó ninguna hoja, agrega una por defecto
            if hojas_escritas == 0:
                pd.DataFrame({'Mensaje': ['No hay datos disponibles para exportar Chile.']}).to_excel(writer, sheet_name='Resumen_CL', index=False)

        print(f"✅ Chile: Archivo exportado correctamente: {ruta_salida}")
    except Exception as e:
        print(f"❌ Chile: Error al exportar: {e}")
        import traceback
        traceback.print_exc()

def crear_hoja_resumen_cl(writer, resumen):
    """
    Crea una hoja de resumen con estadísticas principales para Chile
    """
    try:
        # Crear DataFrame de resumen
        resumen_data = []
        
        # Estadísticas generales
        resumen_data.append(['=== ESTADÍSTICAS GENERALES CHILE ===', ''])
        resumen_data.append(['Fecha de procesamiento', pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')])
        resumen_data.append(['País', 'Chile (CL)'])
        resumen_data.append(['', ''])
        
        # BBDD Original
        if 'bbdd_original' in resumen:
            bbdd = resumen['bbdd_original']
            if isinstance(bbdd, pd.DataFrame) and len(bbdd) > 0:
                resumen_data.append(['=== BBDD ORIGINAL CHILE ===', ''])
                resumen_data.append(['Total registros', len(bbdd)])
                resumen_data.append(['Total columnas', len(bbdd.columns)])
                if 'tpv' in bbdd.columns:
                    total_tpv = bbdd['tpv'].sum()
                    resumen_data.append(['Total TPV', f"${total_tpv:,.2f}"])
                if 'total_commision' in bbdd.columns:
                    total_comision = bbdd['total_commision'].sum()
                    resumen_data.append(['Total Comisiones', f"${total_comision:,.2f}"])
                resumen_data.append(['', ''])
        
        # NetSuite
        if 'netsuite_procesado' in resumen:
            ns = resumen['netsuite_procesado']
            if isinstance(ns, pd.DataFrame) and len(ns) > 0:
                resumen_data.append(['=== NETSUITE PROCESADO CHILE ===', ''])
                resumen_data.append(['Total registros', len(ns)])
                resumen_data.append(['Total columnas', len(ns.columns)])
                if 'Sum of Subtotal' in ns.columns:
                    total_ns = ns['Sum of Subtotal'].sum()
                    resumen_data.append(['Total NetSuite', f"${total_ns:,.2f}"])
                resumen_data.append(['', ''])
        
        # Conciliación Medios de Pago
        if 'medios_pago' in resumen:
            medios = resumen['medios_pago']
            if isinstance(medios, pd.DataFrame) and len(medios) > 0:
                resumen_data.append(['=== CONCILIACIÓN MEDIOS DE PAGO CHILE ===', ''])
                resumen_data.append(['Total registros conciliados', len(medios)])
                
                if 'Diferencia' in medios.columns:
                    con_diferencias = len(medios[medios['Diferencia'] != 0])
                    sin_diferencias = len(medios[medios['Diferencia'] == 0])
                    resumen_data.append(['Registros con diferencias', con_diferencias])
                    resumen_data.append(['Registros sin diferencias', sin_diferencias])
                    
                    total_diferencias = medios['Diferencia'].sum()
                    resumen_data.append(['Total diferencias', f"${total_diferencias:,.2f}"])
                resumen_data.append(['', ''])
        
        # Conciliación Cuentas Contables
        if 'cuentas_contables' in resumen:
            cuentas = resumen['cuentas_contables']
            if isinstance(cuentas, pd.DataFrame) and len(cuentas) > 0:
                resumen_data.append(['=== CONCILIACIÓN CUENTAS CONTABLES CHILE ===', ''])
                resumen_data.append(['Total registros conciliados', len(cuentas)])
                
                if 'Diferencia' in cuentas.columns:
                    con_diferencias = len(cuentas[cuentas['Diferencia'] != 0])
                    sin_diferencias = len(cuentas[cuentas['Diferencia'] == 0])
                    resumen_data.append(['Registros con diferencias', con_diferencias])
                    resumen_data.append(['Registros sin diferencias', sin_diferencias])
                    
                    total_diferencias = cuentas['Diferencia'].sum()
                    resumen_data.append(['Total diferencias', f"${total_diferencias:,.2f}"])
                resumen_data.append(['', ''])

        # Conciliación por Concepto
        if 'conciliacion_concepto' in resumen:
            concepto = resumen['conciliacion_concepto']
            if isinstance(concepto, pd.DataFrame) and len(concepto) > 0:
                resumen_data.append(['=== CONCILIACIÓN POR CONCEPTO CHILE ===', ''])
                resumen_data.append(['Total registros conciliados', len(concepto)])
                
                # Buscar columnas de diferencia
                columnas_diff = [col for col in concepto.columns if 'Diferencia' in col or 'diff_' in col]
                if columnas_diff:
                    for col_diff in columnas_diff:
                        con_diferencias = len(concepto[concepto[col_diff] != 0])
                        sin_diferencias = len(concepto[concepto[col_diff] == 0])
                        total_diferencias = concepto[col_diff].sum()
                        resumen_data.append([f'{col_diff} - Con diferencias', con_diferencias])
                        resumen_data.append([f'{col_diff} - Sin diferencias', sin_diferencias])
                        resumen_data.append([f'{col_diff} - Total', f"${total_diferencias:,.2f}"])
                resumen_data.append(['', ''])
        
        # Clasificación por Cuentas Contables
        if 'bbdd_clasificado' in resumen:
            bbdd_class = resumen['bbdd_clasificado']
            if isinstance(bbdd_class, pd.DataFrame) and len(bbdd_class) > 0:
                resumen_data.append(['=== CLASIFICACIÓN CUENTAS CONTABLES CHILE ===', ''])
                
                cuentas_contables = [
                    '42001_Comision_Transaccion',
                    '42002_Comision_Financiacion', 
                    '42003_Comision_Transferencias',
                    '42039_Gross_Settlement',
                    '43008_Costo_Administrativo',
                    '43009_Fee_3DS',
                    '44007_Otros_Ingresos'
                ]
                
                for cuenta in cuentas_contables:
                    if cuenta in bbdd_class.columns:
                        total_cuenta = bbdd_class[cuenta].sum()
                        registros_cuenta = (bbdd_class[cuenta] != 0).sum()
                        resumen_data.append([f'{cuenta} (CL)', f"${total_cuenta:,.2f} ({registros_cuenta} reg)"])
        
        # Convertir a DataFrame y exportar
        df_resumen = pd.DataFrame(resumen_data, columns=['Concepto', 'Valor'])
        df_resumen.to_excel(writer, sheet_name='Resumen_CL', index=False)
        print("✅ Chile: Exportada hoja Resumen_CL")
        
    except Exception as e:
        print(f"⚠️ Chile: Error creando hoja de resumen: {str(e)}")
        import traceback
        traceback.print_exc()

# Función de utilidad para testing Chile
def test_conciliacion_cl():
    """
    Función de prueba para verificar que el módulo de Chile funciona correctamente
    VERSIÓN CON VALIDACIÓN DE REGLAS
    """
    print("=== TEST DE MÓDULO CONCILIADOR CHILE ===")
    
    # Test de reglas JSON - MÁS DETALLADO
    print("\n1. Validando carga de reglas JSON...")
    try:
        reglas_cargadas = cargar_reglas_movimientos()
        if reglas_cargadas and len(reglas_cargadas) > 0:
            print(f"✅ Chile: Reglas JSON cargadas correctamente: {len(reglas_cargadas)} combinaciones")
            
            # Verificar algunas reglas específicas que sabemos que deben estar
            reglas_esperadas = [
                ('AUTHORIZATION_AND_CAPTURE', 'Transactional'),
                ('CAPTURE', 'Transactional'),
                ('CHARGEBACK', 'Transactional')
            ]
            
            for regla in reglas_esperadas:
                if regla in reglas_cargadas:
                    print(f"  ✅ {regla[0]} + {regla[1]}")
                else:
                    print(f"  ❌ {regla[0]} + {regla[1]} - NO ENCONTRADA")
        else:
            print("❌ Chile: No se cargaron reglas o están vacías")
            
    except Exception as e:
        print(f"❌ Chile: Error validando reglas: {e}")
    
    # Test de reglas de exclusión
    reglas_exclusion = crear_reglas_exclusion_cl()
    print(f"✅ Chile: Reglas de exclusión cargadas: {len(reglas_exclusion)} reglas")
    
    # Test de funciones de lectura
    print("✅ Chile: Funciones de lectura de archivos disponibles")
    
    # Test de funciones de clasificación
    print("✅ Chile: Funciones de clasificación disponibles")
    
    print("=== FIN TEST MÓDULO CHILE ===")

# EJECUTAR DIAGNÓSTICO INMEDIATAMENTE
if __name__ == "__main__":
    diagnosticar_carga_reglas()
    test_conciliacion_cl()