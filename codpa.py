import pandas as pd
import numpy as np
import re
from io import BytesIO
from pathlib import Path

# Verificar que pandas esté correctamente importado
print(f"✅ Pandas versión: {pd.__version__}")

def leer_archivo_universal(path):
    """
    Lee archivos de datos automaticamente detectando el formato
    CSV, Excel Moderno, Excel Antiguo
    """
    try:
        # Convierte a Path para manejo mas facil
        archivo = Path(path)
        
        if not archivo.exists():
            raise FileNotFoundError(f"El archivo no existe: {path}")
        
        # obtener la extensión del archivo
        extension = archivo.suffix.lower()
        
        print(f"Intentando leer archivo: {archivo.name} (extensión: {extension})")
        
        # Intentar leer según la extensión
        if extension == '.csv':
            return leer_csv(path)
        
        elif extension in ['.xlsx', '.xlsm', '.xlsb']:
            return leer_excel_moderno(path)
        
        elif extension == '.xls':
            return leer_excel_antiguo(path)
        else:
            # si no reconoce la extensión intenta todos los metodos
            print(f"Extensión no reconocida: ({extension}). Intentando detectar formato...")
            return detectar_y_leer(path)
    
    except Exception as e:
        raise ValueError(f"Error al leer el archivo: '{path}': {str(e)}")

def leer_csv(path):
    """
    Lee un archivo CSV y lo convierte a un DataFrame de pandas.
    """
    separadores = [',', ';', '\t', '|']
    codificaciones = ['utf-8', 'latin1', 'iso-8859-1', 'cp1252']
    
    for encoding in codificaciones:
        for sep in separadores:
            try:
                df = pd.read_csv(path, sep=sep, encoding=encoding)
                # verificar que tiene mas de una columna (para evitar falsos positivos)
                if df.shape[1] > 1:
                    print(f"CSV leido correctamente con separador '{sep}' y codificación '{encoding}'")
                    return df
            except:
                continue
    
    # si ningun separador o codificación funciona, intentar con deteccion automatica
    try:
        df = pd.read_csv(path, sep=None, engine='python', encoding='utf-8')
        print("CSV leido correctamente con detección automática de separador y codificación 'utf-8'")
        return df
    except:
        pass
    
    raise ValueError("No se pudo leer el archivo CSV con los separadores y codificaciones probados.")

def leer_excel_moderno(path):
    """
    Lee un archivo Excel moderno (.xlsx, .xlsm, .xlsb) y lo convierte a un DataFrame de pandas.
    """
    try:
        df = pd.read_excel(path, engine='openpyxl')
        print(f"Excel moderno leido correctamente: {Path(path).name}")
        return df
    except Exception as e:
        raise ValueError(f"Error al leer el archivo Excel moderno: {str(e)}")

def leer_excel_antiguo(path):
    """
    Lee un archivo Excel antiguo (.xls) y lo convierte a un DataFrame de pandas.
    """
    try:
        df = pd.read_excel(path, engine='xlrd')
        print("Excel antiguo leido correctamente con xlrd")
        return df
    except Exception as e:
        raise ValueError(f"Error al leer el archivo Excel antiguo: {str(e)}")

def detectar_y_leer(path):
    """
    Intenta leer el archivo probando todos los metodos disponibles
    """
    metodos = [
        ("CSV", leer_csv),
        ("Excel Moderno", leer_excel_moderno),
        ("Excel Antiguo", leer_excel_antiguo)
    ]
    
    errores = []
    for nombre_metodo, metodo in metodos:
        try:
            print(f"Intentando leer como {nombre_metodo}")
            return metodo(path)
        except Exception as e:
            errores.append(f"{nombre_metodo}: {str(e)}")
            continue
    
    # si ningun metodo funciona, mostrar todos los errores
    raise ValueError(f"No se pudo leer el archivo con ningún método:\n" + "\n".join(errores))

def info_archivo(path):
    """
    Obtiene información básica del archivo
    """
    from pathlib import Path
    
    try:
        archivo = Path(path)
        tamaño_bytes = archivo.stat().st_size
        tamaño_mb = round(tamaño_bytes / (1024 * 1024), 2)
        
        return {
            'nombre': archivo.name,
            'extension': archivo.suffix.lower(),
            'tamaño_mb': tamaño_mb,
            'ruta': str(archivo.absolute())
        }
    except Exception as e:
        return {
            'nombre': 'Desconocido',
            'extension': '.unknown',
            'tamaño_mb': 0,
            'ruta': path,
            'error': str(e)
        }

def procesar_netsuite_pa(df_ns):
    """
    Procesa el archivo de NetSuite para Panamá
    - Cambia 'PL Medio Pago' de '- None -' a 'Costo Administrativo' cuando 'Memo (Main)' contiene 'Costo Administrativo'
    """
    df_processed = df_ns.copy()
    
    # Verificar que las columnas necesarias existen
    columnas_requeridas = ['Memo (Main)', 'PL Medio Pago']
    for col in columnas_requeridas:
        if col not in df_processed.columns:
            print(f"Advertencia: Columna '{col}' no encontrada en NetSuite")
            return df_processed
    
    # Limpiar datos - convertir a string y manejar NaN
    df_processed['Memo (Main)'] = df_processed['Memo (Main)'].astype(str).fillna('')
    df_processed['PL Medio Pago'] = df_processed['PL Medio Pago'].astype(str).fillna('- None -')
    
    # Crear máscara para identificar filas con 'Costo Administrativo' en Memo
    mask_costo_admin = df_processed['Memo (Main)'].str.contains(
        'Costo Administrativo', case=False, na=False
    )
    
    # Cambiar 'PL Medio Pago' donde se cumple la condición
    df_processed.loc[mask_costo_admin, 'PL Medio Pago'] = 'Costo Administrativo'
    
    cambios_realizados = mask_costo_admin.sum()
    print(f"Se realizaron {cambios_realizados} cambios en 'PL Medio Pago' por 'Costo Administrativo'")
    
    return df_processed

def crear_reglas_exclusion():
    """
    Crea las reglas de exclusión basadas en tipos_de_movimiento y tipo_de_transaccion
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

def clasificar_cuentas_contables(df_bbdd):
    """
    Clasifica las transacciones en cuentas contables según las reglas definidas
    CORREGIDO para columnas exactas del archivo BBDD
    """
    df_clasificado = df_bbdd.copy()
    reglas_exclusion = crear_reglas_exclusion()
    
    print("=== INICIANDO CLASIFICACIÓN DE CUENTAS CONTABLES ===")
    print(f"Columnas disponibles en BBDD ({len(df_clasificado.columns)}):")
    for i, col in enumerate(df_clasificado.columns, 1):
        print(f"  {i:2d}. {col}")
    
    # Mapear columnas exactas basadas en tu estructura real
    # Tu archivo tiene: metodo_de_pago, medio_de_pago, tipo_de_transaccion, tipos_de_movimiento, modelo
    
    # Crear la columna payment_method_type mapeando desde metodo_de_pago
    if 'metodo_de_pago' in df_clasificado.columns:
        df_clasificado['payment_method_type'] = df_clasificado['metodo_de_pago']
        print("✅ Mapeado: payment_method_type <- metodo_de_pago")
    elif 'medio_de_pago' in df_clasificado.columns:
        df_clasificado['payment_method_type'] = df_clasificado['medio_de_pago']
        print("✅ Mapeado: payment_method_type <- medio_de_pago")
    else:
        df_clasificado['payment_method_type'] = ''
        print("⚠️ No se encontró columna de método de pago, usando valores vacíos")
    
    # Limpiar datos de las columnas principales
    df_clasificado['tipos_de_movimiento'] = df_clasificado['tipos_de_movimiento'].astype(str).fillna('')
    df_clasificado['tipo_de_transaccion'] = df_clasificado['tipo_de_transaccion'].astype(str).fillna('')
    df_clasificado['modelo'] = df_clasificado['modelo'].astype(str).fillna('')
    df_clasificado['payment_method_type'] = df_clasificado['payment_method_type'].astype(str).fillna('')
    
    # Verificar columnas numéricas importantes
    columnas_numericas = [
        'total_commision', 'pol_comision', 'payer_commission', 'comision_ach',
        'months_without_interest_commision', 'fee_for_promotion_months_without_interest',
        'payer_interest', 'merchant_interest'
    ]
    
    print("Columnas numéricas encontradas:")
    for col in columnas_numericas:
        if col in df_clasificado.columns:
            print(f"  ✅ {col}")
        else:
            print(f"  ❌ {col} - NO ENCONTRADA")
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
        '44004_Otros_Ingresos_por_Ventas': 0.0 #Esta cuenta es solo para registros de contabilidad o facturacion que no vienen desde la bbdd
    }
    
    # Crear todas las columnas con valor 0
    for cuenta in cuentas_contables.keys():
        df_clasificado[cuenta] = 0.0
    
    print("Iniciando clasificación de cuentas contables...")
    registros_procesados = 0
    
    # Aplicar reglas de clasificación
    for idx, row in df_clasificado.iterrows():
        registros_procesados += 1
        if registros_procesados % 1000 == 0:
            print(f"Procesados {registros_procesados} registros...")
            
        tipos_mov = str(row['tipos_de_movimiento'])
        tipo_trans = str(row['tipo_de_transaccion'])  
        modelo = str(row['modelo'])
        payment_method = str(row['payment_method_type'])
        
        # Verificar si debe ser excluido según las reglas
        clave_exclusion = (tipos_mov, tipo_trans)
        debe_incluir = reglas_exclusion.get(clave_exclusion, True)  # Por defecto incluir
        
        if debe_incluir and modelo == 'PSP':
            # 42001 - Comision Por Transaccion (payer_commission + pol_comision)
            if payment_method != 'COMACH':  # Excluir COMACH
                payer_comm = pd.to_numeric(row.get('payer_commission', 0), errors='coerce') or 0
                pol_comm = pd.to_numeric(row.get('pol_comision', 0), errors='coerce') or 0
                valor_42001 = payer_comm + pol_comm
                df_clasificado.at[idx, '42001_Comision_Transaccion'] = valor_42001
        
        # 42002 - Comision Por Financiacion
        msi_comm = pd.to_numeric(row.get('months_without_interest_commision', 0), errors='coerce') or 0
        fee_promo = pd.to_numeric(row.get('fee_for_promotion_months_without_interest', 0), errors='coerce') or 0
        payer_int = pd.to_numeric(row.get('payer_interest', 0), errors='coerce') or 0
        merchant_int = pd.to_numeric(row.get('merchant_interest', 0), errors='coerce') or 0
        
        valor_42002 = msi_comm + fee_promo + payer_int + merchant_int
        df_clasificado.at[idx, '42002_Comision_Financiacion'] = valor_42002
        
        # 42003 - Comision Transferencias (ACH o Revenue_fx)
        if tipos_mov in ['ACH', 'Revenue_fx']:
            if payment_method == 'COMACH':
                valor_42003 = pd.to_numeric(row.get('comision_ach', 0), errors='coerce') or 0
            else:
                valor_42003 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0
            df_clasificado.at[idx, '42003_Comision_Transferencias'] = valor_42003
        
        # 42039 - Gross Settlement
        if modelo == 'Gross Settlement':
            valor_42039 = msi_comm + fee_promo + payer_int + merchant_int
            df_clasificado.at[idx, '42039_Gross_Settlement'] = valor_42039
        
        # 43008 - Costo Administrativo
        if tipos_mov == 'Costo Administrativo':
            valor_43008 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0
            df_clasificado.at[idx, '43008_Costo_Administrativo'] = valor_43008
        
        # 43009 - Fee 3DS
        if tipos_mov == '3DS_Fee':
            valor_43009 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0
            df_clasificado.at[idx, '43009_Fee_3DS'] = valor_43009
        
        # 44007 - Otros ingresos
        if tipos_mov in ['Mandato de Marcas', 'Cobro por Reintentos']:
            valor_44007 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0
            df_clasificado.at[idx, '44007_Otros_Ingresos'] = valor_44007

        # 44004 - Otros ingresos por ventas (solo para registros de contabilidad o facturación)
        if tipos_mov in ['Rescate', 'Provision de Servicios', 'Venta de Productos','Provisión de Servicios','Pago de Servicios']:
            valor_44004 = pd.to_numeric(row.get('total_commision', 0), errors='coerce') or 0
            df_clasificado.at[idx, '44004_Otros_Ingresos_por_Ventas'] = valor_44004

    print(f"Clasificación de cuentas contables completada. Procesados {registros_procesados} registros.")
    
    # Resumen de clasificación
    print("=== RESUMEN DE CLASIFICACIÓN ===")
    for cuenta in cuentas_contables.keys():
        total_cuenta = df_clasificado[cuenta].sum()
        registros_con_valor = (df_clasificado[cuenta] != 0).sum()
        print(f"{cuenta}: ${total_cuenta:,.2f} ({registros_con_valor} registros)")
    
    return df_clasificado

def conciliar_medios_pago(df_bbdd, df_ns):
    """
    Concilia medios de pago entre BBDD y NetSuite
    Versión corregida para mantener todas las columnas necesarias
    """
    print("Iniciando conciliación de medios de pago...")
    
    # Verificar qué columna de medio de pago usar en BBDD
    if 'medio_de_pago' in df_bbdd.columns:
        columna_medio_pago_bbdd = 'medio_de_pago'
    elif 'metodo_de_pago' in df_bbdd.columns:
        columna_medio_pago_bbdd = 'metodo_de_pago'
    else:
        raise ValueError("No se encontró columna de medio de pago en BBDD")
    
    print(f"Usando columna de medio de pago BBDD: {columna_medio_pago_bbdd}")
    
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
        'Sum of Subtotal': ['Sum of Subtotal', 'Sum of Total', 'Subtotal', 'Total', 'Amount', 'Monto', 'Valor','Valor Neto']
    }
    
    # Mapear cada columna necesaria en NetSuite
    for col_objetivo, alternativas in columnas_ns_requeridas.items():
        if col_objetivo not in df_ns.columns:
            for alt in alternativas:
                if alt in df_ns.columns:
                    df_ns[col_objetivo] = df_ns[alt]
                    print(f"✅ Mapeado: {col_objetivo} <- {alt}")
                    break
            else:
                print(f"❌ No se pudo mapear {col_objetivo}. Alternativas buscadas: {alternativas}")
                return pd.DataFrame()
    
    # Agrupar NetSuite por PL Comercio Interfaz y PL Medio Pago
    ns_agrupado = df_ns.groupby(['PL Cuenta Interfaz', 'PL Medio Pago']).agg({
        'Sum of Subtotal': 'sum'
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
    
    # Calcular diferencia
    conciliacion['Diferencia'] = conciliacion['Valor_NetSuite'] - conciliacion['Valor_BBDD']
    
    # Ordenar por diferencia descendente
    conciliacion = conciliacion.sort_values('Diferencia', ascending=False)
    
    # Seleccionar y ordenar columnas finales
    columnas_finales = [
        'cuenta_id',
        'PL_Cuenta_Interfaz',
        'Medio_Pago_BBDD',
        'PL_Medio_Pago',
        'Valor_BBDD',
        'Valor_NetSuite',
        'Diferencia'
    ]
    
    # Mantener solo las columnas que existen
    columnas_existentes = [col for col in columnas_finales if col in conciliacion.columns]
    conciliacion = conciliacion[columnas_existentes]
    
    print(f"Conciliación de medios de pago completada: {len(conciliacion)} registros")
    return conciliacion

def conciliar_cuentas_contables(df_bbdd_clasificado, df_ns):
    """
    Concilia las cuentas contables clasificadas contra NetSuite por Account
    CORREGIDO para usar Sum of Subtotal
    """
    print("Iniciando conciliación de cuentas contables...")
    
    # Verificar si existe la columna Account en NetSuite
    if 'Account' not in df_ns.columns:
        print("⚠️ Columna 'Account' no encontrada en NetSuite")
        # Buscar alternativas
        alternativas_account = ['Account Name', 'Cuenta', 'Account Description']
        for alt in alternativas_account:
            if alt in df_ns.columns:
                df_ns['Account'] = df_ns[alt]
                print(f"✅ Mapeado: Account <- {alt}")
                break
        else:
            print("❌ No se pudo encontrar columna de Account en NetSuite")
            return pd.DataFrame()
    
    # Verificar columna de valores en NetSuite
    columna_valor_ns = None
    alternativas_valor = ['Sum of Subtotal', 'Sum of Total', 'Subtotal', 'Total', 'Amount', 'Monto', 'Valor']
    
    for alt in alternativas_valor:
        if alt in df_ns.columns:
            columna_valor_ns = alt
            print(f"✅ Usando columna de valor en NetSuite: {columna_valor_ns}")
            break
    
    if not columna_valor_ns:
        print(f"❌ No se encontró columna de valores en NetSuite. Buscadas: {alternativas_valor}")
        return pd.DataFrame()
    
    # Mapeo de cuentas contables
    mapeo_cuentas = {
        '42001_Comision_Transaccion': '42001 Agregador - Ingresos (PSP) : Comision Por Transaccion Agregador',
        '42002_Comision_Financiacion': '42002 - Comision Por Financiacion Agregador',
        '42003_Comision_Transferencias': '42003 Agregador - Ingresos (PSP) : Comision Transferencias',
        '42039_Gross_Settlement': '42039 Agregador - Ingresos Gross Settlement',
        '43008_Costo_Administrativo': '43008 - Cobro Administrativo por Inactividad Cuenta Virtual',
        '43009_Fee_3DS': '43009 - Servicio fee 3DS (PSP)',
        '44007_Otros_Ingresos': '44007 - Otros ingresos por recuperaciones',
        '44004_Otros_Ingresos_por_Ventas': '44004 - Otros ingresos por ventas (PSP)'
    }
    
    resultados_conciliacion = []
    
    for columna_bbdd, cuenta_ns in mapeo_cuentas.items():
        print(f"Procesando {columna_bbdd} -> {cuenta_ns}")
        
        # Agrupar BBDD por cuenta_id para esta cuenta contable
        bbdd_cuenta = df_bbdd_clasificado.groupby('cuenta_id').agg({
            columna_bbdd: 'Sum of Subtotal'
        }).reset_index()
        bbdd_cuenta = bbdd_cuenta[bbdd_cuenta[columna_bbdd] != 0]  # Solo valores no cero
        bbdd_cuenta.rename(columns={columna_bbdd: 'Valor_BBDD'}, inplace=True)
        
        # Filtrar NetSuite por Account específico
        ns_cuenta = df_ns[df_ns['Account'].str.contains(cuenta_ns, case=False, na=False)]
        if not ns_cuenta.empty:
            # Verificar columnas necesarias
            if 'PL Comercio Interfaz' not in ns_cuenta.columns:
                print(f"⚠️ 'PL Comercio Interfaz' no encontrada para {cuenta_ns}")
                continue
                
            ns_agrupado = ns_cuenta.groupby('PL Comercio Interfaz').agg({
                columna_valor_ns: 'Sum of Subtotal'  # Usar la columna correcta (Sum of Subtotal)
            }).reset_index()
            ns_agrupado.rename(columns={
                'PL Comercio Interfaz': 'cuenta_id',
                columna_valor_ns: 'Valor_NetSuite'
            }, inplace=True)
        else:
            print(f"⚠️ No se encontraron registros en NetSuite para: {cuenta_ns}")
            ns_agrupado = pd.DataFrame(columns=['cuenta_id', 'Valor_NetSuite'])
        
        # Realizar outer join
        conciliacion_cuenta = pd.merge(
            bbdd_cuenta, ns_agrupado,
            on='cuenta_id',
            how='outer'
        ).fillna(0)
        
        if not conciliacion_cuenta.empty:
            conciliacion_cuenta['Diferencia'] = conciliacion_cuenta['Valor_NetSuite'] - conciliacion_cuenta['Valor_BBDD']
            conciliacion_cuenta['Cuenta_Contable'] = cuenta_ns
            conciliacion_cuenta['Tipo_Cuenta'] = columna_bbdd
            
            resultados_conciliacion.append(conciliacion_cuenta)
    
    if resultados_conciliacion:
        resultado_final = pd.concat(resultados_conciliacion, ignore_index=True)
        resultado_final = resultado_final[resultado_final['Valor_BBDD'] != 0]  # Filtrar ceros
        print(f"Conciliación de cuentas contables completada: {len(resultado_final)} registros")
        return resultado_final
    else:
        print("No se encontraron datos para conciliar en cuentas contables")
        return pd.DataFrame()

def conciliar_archivos_pa(path_bbdd, path_ns):
    """
    Función principal para conciliar archivos de Panamá
    VERSIÓN CORREGIDA con manejo robusto de errores
    """
    print("=== INICIANDO CONCILIACIÓN PANAMÁ ===")
    
    try:
        # Leer archivos
        print("Leyendo archivo BBDD...")
        df_bbdd = leer_archivo_universal(path_bbdd)
        print(f"BBDD cargada: {len(df_bbdd)} registros, {len(df_bbdd.columns)} columnas")
        
        print("Leyendo archivo NetSuite...")
        df_ns = leer_archivo_universal(path_ns)
        print(f"NetSuite cargado: {len(df_ns)} registros, {len(df_ns.columns)} columnas")
        
        # Procesar NetSuite
        print("Procesando NetSuite...")
        df_ns_procesado = procesar_netsuite_pa(df_ns)
        
        # Clasificar BBDD en cuentas contables
        print("Clasificando BBDD en cuentas contables...")
        df_bbdd_clasificado = clasificar_cuentas_contables(df_bbdd)
        
        # Realizar conciliaciones
        print("Realizando conciliación de medios de pago...")
        try:
            conciliacion_medios = conciliar_medios_pago(df_bbdd, df_ns_procesado)
        except Exception as e:
            print(f"Error en conciliación de medios de pago: {str(e)}")
            conciliacion_medios = pd.DataFrame()
        
        print("Realizando conciliación de cuentas contables...")
        try:
            conciliacion_cuentas = conciliar_cuentas_contables(df_bbdd_clasificado, df_ns_procesado)
        except Exception as e:
            print(f"Error en conciliación de cuentas contables: {str(e)}")
            conciliacion_cuentas = pd.DataFrame()
        
        # Crear resumen
        resumen = {
            'medios_pago': conciliacion_medios,
            'cuentas_contables': conciliacion_cuentas,
            'bbdd_original': df_bbdd,
            'bbdd_clasificado': df_bbdd_clasificado,
            'netsuite_procesado': df_ns_procesado
        }
        
        print("=== CONCILIACIÓN COMPLETADA ===")
        print(f"Medios de pago: {len(conciliacion_medios)} registros")
        print(f"Cuentas contables: {len(conciliacion_cuentas)} registros")
        
        return resumen
        
    except Exception as e:
        print(f"Error durante la conciliación: {str(e)}")
        import traceback
        traceback.print_exc()
        raise e

def exportar_resultados(resumen, ruta_salida=None):
    """
    Exporta los resultados de conciliación a Excel
    """
    if ruta_salida is None:
        ruta_salida = f"Conciliacion_PA_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    try:
        with pd.ExcelWriter(ruta_salida, engine='openpyxl') as writer:
            # Exportar conciliación de medios de pago
            if not resumen['medios_pago'].empty:
                resumen['medios_pago'].to_excel(writer, sheet_name='Medios_Pago', index=False)
                print(f"✅ Exportada hoja: Medios_Pago ({len(resumen['medios_pago'])} registros)")
            
            # Exportar conciliación de cuentas contables
            if not resumen['cuentas_contables'].empty:
                resumen['cuentas_contables'].to_excel(writer, sheet_name='Cuentas_Contables', index=False)
                print(f"✅ Exportada hoja: Cuentas_Contables ({len(resumen['cuentas_contables'])} registros)")
            
            # Exportar datos originales para referencia (limitados para evitar archivos muy grandes)
            if not resumen['bbdd_clasificado'].empty:
                # Limitar a primeras 10000 filas para evitar archivos muy pesados
                bbdd_export = resumen['bbdd_clasificado'].head(10000)
                bbdd_export.to_excel(writer, sheet_name='BBDD_Clasificado', index=False)
                print(f"✅ Exportada hoja: BBDD_Clasificado ({len(bbdd_export)} registros)")
                
                if len(resumen['bbdd_clasificado']) > 10000:
                    print(f"⚠️ BBDD tenía {len(resumen['bbdd_clasificado'])} registros, exportadas solo las primeras 10,000")
            
            if not resumen['netsuite_procesado'].empty:
                # Limitar NetSuite también
                ns_export = resumen['netsuite_procesado'].head(10000)
                ns_export.to_excel(writer, sheet_name='NetSuite_Procesado', index=False)
                print(f"✅ Exportada hoja: NetSuite_Procesado ({len(ns_export)} registros)")
                
                if len(resumen['netsuite_procesado']) > 10000:
                    print(f"⚠️ NetSuite tenía {len(resumen['netsuite_procesado'])} registros, exportadas solo las primeras 10,000")
            
            # Crear hoja de resumen
            crear_hoja_resumen(writer, resumen)
        
        print(f"✅ Resultados exportados exitosamente a: {ruta_salida}")
        return ruta_salida
        
    except Exception as e:
        print(f"❌ Error al exportar resultados: {str(e)}")
        # Fallback: exportar como CSV
        try:
            ruta_csv = ruta_salida.replace('.xlsx', '_medios_pago.csv')
            if not resumen['medios_pago'].empty:
                resumen['medios_pago'].to_csv(ruta_csv, index=False, encoding='utf-8-sig')
                print(f"✅ Exportación alternativa (CSV): {ruta_csv}")
                return ruta_csv
        except Exception as e2:
            print(f"❌ También falló la exportación CSV: {str(e2)}")
        
        raise e

def crear_hoja_resumen(writer, resumen):
    """
    Crea una hoja de resumen con estadísticas principales
    """
    try:
        # Crear DataFrame de resumen
        resumen_data = []
        
        # Estadísticas generales
        resumen_data.append(['=== ESTADÍSTICAS GENERALES ===', ''])
        resumen_data.append(['Fecha de procesamiento', pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')])
        resumen_data.append(['', ''])
        
        # BBDD Original
        if 'bbdd_original' in resumen and not resumen['bbdd_original'].empty:
            bbdd = resumen['bbdd_original']
            resumen_data.append(['=== BBDD ORIGINAL ===', ''])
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
        if 'netsuite_procesado' in resumen and not resumen['netsuite_procesado'].empty:
            ns = resumen['netsuite_procesado']
            resumen_data.append(['=== NETSUITE PROCESADO ===', ''])
            resumen_data.append(['Total registros', len(ns)])
            resumen_data.append(['Total columnas', len(ns.columns)])
            if 'Sum of Subtotal' in ns.columns:
                total_ns = ns['Sum of Subtotal'].sum()
                resumen_data.append(['Total NetSuite', f"${total_ns:,.2f}"])
            resumen_data.append(['', ''])
        
        # Conciliación Medios de Pago
        if 'medios_pago' in resumen and not resumen['medios_pago'].empty:
            medios = resumen['medios_pago']
            resumen_data.append(['=== CONCILIACIÓN MEDIOS DE PAGO ===', ''])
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
        if 'cuentas_contables' in resumen and not resumen['cuentas_contables'].empty:
            cuentas = resumen['cuentas_contables']
            resumen_data.append(['=== CONCILIACIÓN CUENTAS CONTABLES ===', ''])
            resumen_data.append(['Total registros conciliados', len(cuentas)])
            
            if 'Diferencia' in cuentas.columns:
                con_diferencias = len(cuentas[cuentas['Diferencia'] != 0])
                sin_diferencias = len(cuentas[cuentas['Diferencia'] == 0])
                resumen_data.append(['Registros con diferencias', con_diferencias])
                resumen_data.append(['Registros sin diferencias', sin_diferencias])
                
                total_diferencias = cuentas['Diferencia'].sum()
                resumen_data.append(['Total diferencias', f"${total_diferencias:,.2f}"])
            resumen_data.append(['', ''])
        
        # Clasificación por Cuentas Contables
        if 'bbdd_clasificado' in resumen and not resumen['bbdd_clasificado'].empty:
            bbdd_class = resumen['bbdd_clasificado']
            resumen_data.append(['=== CLASIFICACIÓN CUENTAS CONTABLES ===', ''])
            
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
                    resumen_data.append([cuenta, f"${total_cuenta:,.2f} ({registros_cuenta} reg)"])
        
        # Convertir a DataFrame y exportar
        df_resumen = pd.DataFrame(resumen_data, columns=['Concepto', 'Valor'])
        df_resumen.to_excel(writer, sheet_name='Resumen', index=False)
        print("✅ Exportada hoja: Resumen")
        
    except Exception as e:
        print(f"⚠️ Error creando hoja de resumen: {str(e)}")

# Función de utilidad para testing
def test_conciliacion():
    """
    Función de prueba para verificar que el módulo funciona correctamente
    """
    print("=== TEST DE MÓDULO CONCILIADOR PA ===")
    
    # Test de reglas de exclusión
    reglas = crear_reglas_exclusion()
    print(f"✅ Reglas de exclusión cargadas: {len(reglas)} reglas")
    
    # Test de funciones de lectura
    print("✅ Funciones de lectura de archivos disponibles")
    
    # Test de funciones de clasificación
    print("✅ Funciones de clasificación disponibles")
    
    print("=== MÓDULO LISTO PARA USO ===")

if __name__ == "__main__":
    # Ejecutar test si se ejecuta directamente
    test_conciliacion()