# Especificación funcional

## Evolución de `day-trader-skill`: Multi-Source Data Intelligence V2 con Alpaca

**Versión:** 2.0\
**Fecha:** 14 de diciembre de 2026\
**Estado:** Borrador funcional para validación\
**Proyecto base:** `day-trader-skill`\
**Modalidad:** Investigación y operación (*Research & Trading*)\
**Broker principal:** Alpaca\
**Mercado inicial:** Acciones de Estados Unidos (*US Equities*)

------------------------------------------------------------------------

## Control del documento

  -----------------------------------------------------------------------
  Elemento                            Descripción
  ----------------------------------- -----------------------------------
  Nombre                              Multi-Source Data Intelligence V2

  Tipo                                Especificación funcional de
                                      software

  Propósito                           Definir el comportamiento esperado
                                      antes del diseño técnico y
                                      desarrollo

  Usuarios previstos                  Administrador, analista, trader y
                                      auditor
  -----------------------------------------------------------------------

## 1. Resumen ejecutivo

El objetivo es evolucionar `day-trader-skill` desde un conjunto de
herramientas de análisis bursátil que consulta fuentes aisladas hacia
una plataforma integrada de inteligencia de mercado denominada
**Multi-Source Data Intelligence V2**.

La nueva versión permitirá consultar, validar, comparar y consolidar
información de distintos proveedores antes de utilizarla para generar
análisis, señales o planes de operación.

La solución tendrá dos objetivos principales:

1.  **Investigación de mercado:** recopilar información financiera,
    histórica, fundamental y de noticias para analizar instrumentos
    bursátiles.
2.  **Operación bursátil:** generar planes de entrada y salida, evaluar
    riesgos y gestionar operaciones mediante Alpaca, inicialmente en
    modo de simulación (*Paper Trading*).

**Objetivo funcional principal:** construir un sistema que integre
múltiples fuentes de información, evalúe automáticamente su calidad y
proporcione datos confiables para respaldar decisiones de investigación
y operación bursátil, manteniendo la ejecución de órdenes bajo controles
de riesgo y aprobación explícita.

## 2. Situación actual y problema identificado

El repositorio actual utiliza distintas fuentes para obtener información
de mercado, noticias y datos regulatorios. Entre ellas:

-   Yahoo Finance: precios e información histórica.
-   Nasdaq Trader: listados de símbolos.
-   SEC EDGAR: información financiera y presentaciones regulatorias.
-   House Clerk: información pública relacionada con operaciones
    declaradas por congresistas.
-   Alpaca: integración de broker y datos de mercado según la
    configuración.

El problema no es únicamente la cantidad de fuentes. Cada proveedor
puede presentar diferencias en actualización, cobertura, formato,
disponibilidad y precisión.

Ejemplos:

-   Yahoo Finance utiliza endpoints no oficiales y puede presentar
    retrasos, cambios o límites de consulta.
-   Alpaca puede proporcionar datos IEX o SIP, según el plan y los
    permisos contratados.
-   Dos proveedores pueden presentar precios diferentes porque utilizan
    mercados, horarios, condiciones o tipos de datos distintos.
-   Una fuente puede dejar de responder sin que las herramientas
    dependientes detecten oportunamente el problema.

**Solución propuesta:** incorporar una capa central de proveedores y un
motor de calidad de datos que controle estas situaciones antes de que la
información llegue a los módulos de análisis y trading.

## 3. Objetivos del sistema

### 3.1 Objetivo general

Desarrollar una arquitectura funcional de inteligencia de mercado
multi-fuente que integre Alpaca y otros proveedores, valide la calidad
de los datos y los utilice consistentemente en investigación y operación
bursátil.

### 3.2 Objetivos específicos

1.  Integrar Alpaca como broker principal y proveedor prioritario de
    datos de mercado.
2.  Incorporar proveedores secundarios para contrastar y complementar
    información.
3.  Centralizar la consulta y normalización de datos financieros.
4.  Validar automáticamente integridad, consistencia, vigencia y
    disponibilidad.
5.  Asignar indicadores de calidad a los datos recibidos.
6.  Evitar señales operativas basadas en información inválida o
    desactualizada.
7.  Mantener historial de datos, señales, decisiones y operaciones.
8.  Incorporar controles de riesgo y aprobación antes de enviar órdenes.
9.  Mantener investigación y simulación sin ejecutar operaciones reales.

## 4. Alcance funcional

### 4.1 Componentes incluidos

  -----------------------------------------------------------------------
  Código                  Componente              Función principal
  ----------------------- ----------------------- -----------------------
  RF-01                   Gestión de proveedores  Configurar y
                                                  administrar fuentes

  RF-02                   Integración de mercado  Consultar precios,
                                                  cotizaciones y velas

  RF-03                   Normalización           Homologar datos
                                                  recibidos

  RF-04                   Calidad de datos        Validar integridad,
                                                  vigencia y consistencia

  RF-05                   Reconciliación          Comparar información
                                                  entre proveedores

  RF-06                   Inteligencia de mercado Analizar instrumentos y
                                                  condiciones

  RF-07                   Generación de señales   Identificar
                                                  oportunidades de
                                                  entrada y salida

  RF-08                   Gestión de riesgos      Evaluar límites y
                                                  exposición

  RF-09                   Integración con Alpaca  Consultar cuentas,
                                                  posiciones y gestionar
                                                  órdenes

  RF-10                   Investigación histórica Simular estrategias y
                                                  analizar resultados

  RF-11                   Alertas                 Informar eventos
                                                  relevantes y anomalías

  RF-12                   Auditoría               Registrar fuentes,
                                                  datos, señales y
                                                  operaciones
  -----------------------------------------------------------------------

### 4.2 Fuera del alcance inicial

-   Operación autónoma sin aprobación del usuario.
-   Trading de alta frecuencia (*High-Frequency Trading*).
-   Ejecución basada en datos tick-by-tick como requisito obligatorio.
-   Modelos predictivos de IA con garantía de rentabilidad.
-   Administración de múltiples brokers.
-   Opciones, futuros, criptomonedas u otros instrumentos fuera del
    alcance inicial de acciones estadounidenses.

## 5. Arquitectura funcional propuesta

La arquitectura se organiza en cinco capas:

1.  **Interacción:** Claude Skills, MCP, usuario y API.
2.  **Inteligencia de mercado:** Scanner, News & Analyst, Entry/Exit,
    Risk Manager, Time Machine, Portfolio y Budget.
3.  **Calidad de datos:** validación, normalización, reconciliación y
    puntuación.
4.  **Proveedores:** Alpaca, Massive, Yahoo Finance, SEC EDGAR, Nasdaq
    Trader, fuentes de noticias y House Clerk.
5.  **Persistencia y ejecución:** PostgreSQL, Redis, Parquet y Alpaca
    Trading API.

### 5.1 Principios arquitectónicos

-   Los módulos de análisis no deben conectarse directamente a
    proveedores externos.
-   Todas las consultas deben pasar por la capa de integración y el
    motor de calidad.
-   Los proveedores deben poder sustituirse o ampliarse sin reescribir
    las reglas de negocio.
-   La procedencia y los timestamps deben conservarse durante todo el
    flujo.
-   La generación de una señal no debe enviar automáticamente una orden.
-   La ejecución debe estar separada del análisis y protegida por
    controles de riesgo y aprobación.

## 6. Descripción funcional de los módulos

### 6.1 RF-01. Gestión de proveedores de información

**Objetivo:** administrar las fuentes externas desde las cuales el
sistema obtiene información financiera.

El sistema deberá permitir:

-   Registrar proveedores y configurar credenciales y parámetros de
    conexión.
-   Definir proveedor principal, secundario o auxiliar por tipo de
    información.
-   Activar o desactivar proveedores.
-   Configurar los tipos de información que proporciona cada uno.
-   Consultar disponibilidad, errores, límites de consumo y
    restricciones de suscripción.

  -----------------------------------------------------------------------
  Proveedor               Uso funcional           Prioridad inicial
  ----------------------- ----------------------- -----------------------
  Alpaca Market Data      Precios, cotizaciones y Principal
                          velas                   

  Massive                 Datos históricos y      Secundario
                          contraste               

  Yahoo Finance           Información auxiliar e  Complementario
                          histórica               

  SEC EDGAR               Estados financieros y   Principal para
                          reportes regulatorios   información SEC

  Nasdaq Trader           Universo de símbolos    Complementario

  Benzinga                Noticias y eventos      Opcional

  House Clerk             Operaciones declaradas  Complementario
                          por congresistas        
  -----------------------------------------------------------------------

La prioridad define el orden de consulta, pero no garantiza que un
proveedor sea siempre el más preciso para todos los tipos de
información.

### 6.2 RF-02. Integración de datos de mercado

**Objetivo:** obtener información bursátil de manera uniforme,
independientemente del proveedor.

  Tipo              Descripción
  ----------------- ------------------------------------------------------
  Quotes            Mejor precio comprador (*bid*) y vendedor (*ask*)
  Trades            Últimas transacciones reportadas
  Bars              Velas con apertura, máximo, mínimo, cierre y volumen
  Snapshots         Resumen de un instrumento
  Historical Data   Información histórica para análisis y simulación
  Market Status     Estado de la sesión bursátil

Cada dato recibido deberá conservar:

-   Símbolo bursátil y tipo de información.
-   Valor recibido.
-   Fecha y hora del dato en el proveedor.
-   Fecha y hora de recepción.
-   Proveedor de origen y tipo de feed.
-   Temporalidad, cuando corresponda.
-   Estado de validación.

**Consideración sobre Alpaca:** IEX corresponde a una bolsa individual,
mientras que SIP consolida información de las bolsas estadounidenses. El
sistema debe identificar cuál está utilizando y no presentar ambos feeds
como equivalentes. La disponibilidad de SIP dependerá del plan y
permisos contratados.

### 6.3 RF-03. Normalización de información

**Objetivo:** convertir datos de diferentes proveedores a una estructura
común.

  Campo           Descripción
  --------------- ---------------------------
  `symbol`        Símbolo bursátil
  `bid_price`     Precio comprador
  `ask_price`     Precio vendedor
  `last_price`    Último precio
  `volume`        Volumen negociado
  `timestamp`     Fecha y hora del dato
  `received_at`   Fecha y hora de recepción
  `provider`      Proveedor
  `feed`          Tipo de mercado
  `timeframe`     Temporalidad

Los módulos de análisis no necesitarán conocer la estructura original de
cada API.

### 6.4 RF-04. Motor de calidad de datos (Trader Data Quality Engine)

**Objetivo:** determinar si la información recibida puede utilizarse de
manera segura en investigación y análisis bursátil.

El motor evaluará cinco dimensiones:

  -----------------------------------------------------------------------
  Dimensión               Qué valida              Ejemplo
  ----------------------- ----------------------- -----------------------
  Vigencia                Si la información está  Cotización antigua
                          actualizada             

  Integridad              Si contiene campos      Falta el cierre
                          necesarios              

  Consistencia            Si los valores son      Máximo menor que mínimo
                          coherentes              

  Reconciliación          Diferencias entre       Precios incompatibles
                          fuentes comparables     

  Disponibilidad          Si el proveedor         API caída o limitada
                          responde correctamente  
  -----------------------------------------------------------------------

#### Reglas funcionales

1.  El símbolo debe existir y estar identificado correctamente.
2.  Los precios deben ser positivos y numéricos.
3.  En una vela, el máximo no puede ser menor que el mínimo.
4.  La apertura y el cierre deben estar dentro del rango mínimo-máximo.
5.  El volumen no puede ser negativo.
6.  Los timestamps deben ser válidos y corresponder a la temporalidad
    solicitada.
7.  Debe identificarse si los datos corresponden a mercado abierto,
    premarket, after-hours o mercado cerrado.
8.  Las cotizaciones deben cumplir los umbrales de vigencia
    configurados.
9.  Las diferencias entre proveedores deben analizarse considerando tipo
    de dato, feed y hora de observación.
10. Los datos que incumplan reglas críticas no deben utilizarse para
    generar señales operativas.

#### Puntuación de calidad

Se propone una puntuación configurable de 0 a 100:

  Dimensión               Peso
  ---------------- -----------
  Vigencia                25 %
  Integridad              20 %
  Consistencia            25 %
  Reconciliación          20 %
  Disponibilidad          10 %
  **Total**          **100 %**

La puntuación no sustituye las reglas críticas: un dato inválido no se
vuelve aceptable por obtener una calificación promedio alta.

#### Estados funcionales

  -----------------------------------------------------------------------
  Estado                  Umbral o condición      Comportamiento
  ----------------------- ----------------------- -----------------------
  HEALTHY                 90--100                 Apto para el uso
                                                  previsto, sin errores
                                                  críticos

  DEGRADED                75--89                  Utilizable con
                                                  advertencias y
                                                  restricciones

  WARNING                 50--74                  Requiere revisión; no
                                                  habilitado para uso
                                                  operativo por defecto

  STALE                   Dato vencido            Fuera del umbral de
                                                  vigencia

  INVALID                 Regla crítica           No válido
                          incumplida              
  -----------------------------------------------------------------------

Los estados STALE e INVALID prevalecen sobre la puntuación numérica.

Ejemplo: si Alpaca entrega una cotización con antigüedad superior al
límite configurado, el sistema la marca como STALE, genera un evento de
calidad y evita que el módulo de entrada la utilice.

### 6.5 RF-05. Reconciliación entre proveedores

**Objetivo:** comparar información de distintas fuentes para identificar
diferencias y anomalías.

Ejemplo ilustrativo:

  Campo         Alpaca SIP      Massive
  ----------- ------------ ------------
  Símbolo             AAPL         AAPL
  Precio        USD 250.00   USD 250.03
  Timestamp       10:30:00     10:30:01
  Estado            Válido       Válido

La reconciliación deberá considerar:

-   Mismo instrumento.
-   Mismo tipo de dato: trade, quote o bar.
-   Misma temporalidad y sesión.
-   Horarios compatibles.
-   Feed y cobertura de mercado.
-   Ajustes por eventos corporativos cuando corresponda.

No se deben comparar directamente datos que representen cosas
diferentes. Una última transacción no es equivalente al punto medio
entre bid y ask.

Ante una diferencia significativa, el sistema deberá registrar la
discrepancia, identificar proveedores, calcular diferencia absoluta y
porcentual, generar una alerta y determinar si el dato puede utilizarse
para investigación u operación.

### 6.6 RF-06. Scanner de mercado

**Objetivo:** identificar instrumentos que cumplan condiciones definidas
por el usuario o las estrategias disponibles.

El scanner deberá permitir:

-   Buscar instrumentos por símbolo.
-   Filtrar por precio y volumen.
-   Identificar movimientos porcentuales y volatilidad.
-   Filtrar por liquidez y spread.
-   Aplicar criterios técnicos.
-   Consultar calidad de datos.
-   Mostrar procedencia de la información.

**Resultado esperado:** lista ordenada de instrumentos candidatos, con
advertencias y calidad de datos.

### 6.7 RF-07. Análisis de noticias y eventos

**Objetivo:** complementar el análisis técnico con información pública y
acontecimientos que puedan afectar al mercado.

El módulo deberá consultar noticias, identificar instrumentos
relacionados, registrar fuente y fecha, detectar duplicados, clasificar
eventos y consultar presentaciones regulatorias de SEC EDGAR.

Categorías iniciales:

-   Resultados financieros.
-   Cambios de dirección.
-   Fusiones y adquisiciones.
-   Cambios regulatorios.
-   Anuncios corporativos.
-   Investigaciones y litigios.
-   Cambios de calificación de analistas.

Las noticias serán contexto, no señales automáticas de compra o venta.

### 6.8 RF-08. Generación de señales y planes de trading

**Objetivo:** producir análisis estructurados para evaluar posibles
operaciones.

El sistema deberá evaluar condiciones técnicas, identificar entradas,
calcular stop-loss y objetivos, estimar relación riesgo/beneficio,
evaluar liquidez y spread y determinar cumplimiento de reglas de riesgo.

Cada señal deberá incluir:

  Campo                  Descripción
  ---------------------- ------------------------------------
  Instrumento            Símbolo analizado
  Estrategia             Estrategia aplicada
  Dirección              Long o Short, según permisos
  Precio de referencia   Precio utilizado
  Entrada propuesta      Nivel estimado
  Stop-loss              Nivel de salida por pérdida
  Take-profit            Objetivo de salida
  Riesgo estimado        Pérdida potencial
  Relación R/R           Riesgo frente a beneficio esperado
  Calidad de datos       Estado y puntuación
  Fuentes                Proveedores utilizados
  Timestamp              Momento del análisis
  Justificación          Motivo de la señal

Una señal no equivale a una orden y no debe enviarse automáticamente al
broker.

### 6.9 RF-09. Gestión de riesgos

**Objetivo:** verificar que una operación propuesta respete los límites
definidos por el usuario.

El módulo deberá permitir configurar capital disponible, riesgo máximo
por operación, pérdida máxima diaria, número máximo de operaciones
abiertas, exposición máxima por instrumento y cartera, relación
riesgo/beneficio mínima y restricciones por estrategia y calidad de
datos.

El tamaño de posición se calculará según el riesgo monetario permitido y
la distancia entre entrada y stop-loss.

**Ejemplo ilustrativo:**

-   Capital de referencia: USD 10.000.
-   Riesgo máximo por operación: 1 %.
-   Riesgo monetario: USD 100.
-   Entrada propuesta: USD 50.
-   Stop-loss: USD 48.

`Acciones = 100 / (50 - 48) = 50`

El resultado es 50 acciones, antes de considerar comisiones, slippage y
restricciones adicionales.

### 6.10 RF-10. Integración con Alpaca Broker

**Objetivo:** conectar las funcionalidades de trading con la cuenta del
usuario en Alpaca.

El sistema deberá consultar cuenta, saldo, posiciones, órdenes y
operaciones; crear órdenes de compra y venta; cancelar órdenes cuando el
broker lo permita; consultar estados; sincronizar posiciones y
ejecuciones; y registrar respuestas del broker.

#### Flujo de ejecución

1.  El sistema identifica una oportunidad.
2.  Construye el plan de operación.
3.  Valida datos y riesgo.
4.  Presenta el detalle al usuario.
5.  Solicita aprobación explícita.
6.  Envía la orden a Alpaca.
7.  Recibe y consulta actualizaciones de estado.
8.  Registra ejecución confirmada o rechazo.
9.  Actualiza posiciones y auditoría.

#### Reglas de seguridad

1.  Paper Trading será el modo predeterminado.
2.  Live permanecerá deshabilitado inicialmente.
3.  Ninguna orden podrá enviarse sin aprobación explícita.
4.  Toda orden deberá pasar por el módulo de riesgo.
5.  Se utilizarán identificadores únicos para evitar duplicación de
    órdenes.
6.  Una orden solo se considerará ejecutada cuando Alpaca confirme su
    estado.
7.  Las posiciones internas deberán reconciliarse con las del broker.
8.  Las credenciales no se almacenarán en archivos versionados.

### 6.11 RF-11. Time Machine: simulación y evaluación histórica

**Objetivo:** analizar estrategias utilizando información histórica.

El módulo deberá permitir seleccionar instrumentos, períodos,
estrategias y parámetros; ejecutar simulaciones; incorporar costos y
slippage; evaluar escenarios y comparar estrategias.

Indicadores mínimos:

  Indicador       Descripción
  --------------- ---------------------------------------------
  Win Rate        Porcentaje de operaciones ganadoras
  Profit Factor   Ganancia bruta / pérdida bruta
  Expectancy      Resultado esperado por operación
  Max Drawdown    Máxima caída del capital
  Sharpe Ratio    Rendimiento ajustado al riesgo
  Sortino Ratio   Rendimiento ajustado a volatilidad negativa
  MAE             Máxima excursión adversa
  MFE             Máxima excursión favorable
  Holding Time    Tiempo de permanencia

El sistema deberá evitar look-ahead bias, survivorship bias, uso de
información futura y simulaciones que ignoren costos y slippage. Los
resultados son simulaciones, no predicciones ni garantías de
rentabilidad.

### 6.12 RF-12. Alertas y notificaciones

**Objetivo:** informar eventos que requieren atención.

Alertas por caída de proveedor, retraso de datos, discrepancias, datos
inválidos, instrumentos que cumplen criterios, señales, límites de
riesgo, órdenes rechazadas o ejecutadas y diferencias entre posiciones
internas y del broker.

Cada alerta deberá incluir fecha, hora, instrumento, prioridad,
descripción y acción recomendada.

### 6.13 RF-13. Auditoría y trazabilidad

**Objetivo:** garantizar que los resultados puedan explicarse y
reproducirse.

Se deberá registrar fuente de datos, versión de integración, timestamps,
validaciones, puntuación de calidad, discrepancias, estrategia y
parámetros, señal, plan, aprobación, orden, respuesta de Alpaca,
ejecución y resultado final.

Cada señal y operación deberá relacionarse con los datos que dieron
origen a su análisis.

## 7. Requisitos funcionales consolidados

  Código   Requisito funcional                         Prioridad
  -------- ------------------------------------------- -----------
  RF-001   Configurar proveedores y credenciales       Alta
  RF-002   Consultar disponibilidad de proveedores     Alta
  RF-003   Obtener cotizaciones y velas de Alpaca      Alta
  RF-004   Consultar datos históricos                  Alta
  RF-005   Integrar fuentes secundarias                Alta
  RF-006   Normalizar información recibida             Alta
  RF-007   Validar integridad de datos                 Alta
  RF-008   Evaluar vigencia de datos                   Alta
  RF-009   Comparar datos entre proveedores            Alta
  RF-010   Asignar puntuación y estado de calidad      Alta
  RF-011   Bloquear datos inválidos para operaciones   Alta
  RF-012   Ejecutar búsquedas mediante Scanner         Alta
  RF-013   Consultar noticias y eventos                Media
  RF-014   Generar señales y planes de trading         Alta
  RF-015   Calcular tamaño de posición y riesgo        Alta
  RF-016   Consultar cuenta y posiciones Alpaca        Alta
  RF-017   Enviar órdenes con aprobación               Alta
  RF-018   Consultar y reconciliar órdenes             Alta
  RF-019   Ejecutar simulaciones históricas            Alta
  RF-020   Generar alertas                             Media
  RF-021   Registrar auditoría y trazabilidad          Alta
  RF-022   Comparar rendimiento de estrategias         Media

## 8. Reglas de negocio

  -----------------------------------------------------------------------
  Código                              Regla
  ----------------------------------- -----------------------------------
  RN-01                               Toda información de mercado
                                      conserva su fuente de origen.

  RN-02                               Ningún dato se utiliza sin las
                                      validaciones correspondientes a su
                                      uso.

  RN-03                               Un dato INVALID no alimenta señales
                                      operativas.

  RN-04                               Un dato STALE no se utiliza para
                                      decisiones que requieren vigencia.

  RN-05                               Las diferencias entre proveedores
                                      se evalúan con datos comparables.

  RN-06                               Un proveedor secundario solo se
                                      utiliza si cumple calidad y
                                      cobertura configuradas.

  RN-07                               Todo cambio de proveedor queda
                                      registrado.

  RN-08                               El sistema no cambia
                                      silenciosamente de SIP a IEX.

  RN-09                               Generar señales no implica ejecutar
                                      órdenes.

  RN-10                               Toda operación cumple las reglas de
                                      riesgo.

  RN-11                               Toda orden requiere aprobación
                                      explícita.

  RN-12                               Paper Trading es el modo
                                      predeterminado.

  RN-13                               Live permanece deshabilitado hasta
                                      habilitación expresa y protegida.

  RN-14                               Una orden no se considera ejecutada
                                      hasta confirmación del broker.

  RN-15                               Toda operación tiene trazabilidad
                                      desde los datos hasta el resultado.

  RN-16                               Los resultados históricos
                                      identifican estrategia y datos
                                      utilizados.
  -----------------------------------------------------------------------

### 8.1 Política de contingencia de proveedores

Cuando falle el proveedor principal:

1.  Detectar y registrar el problema.
2.  Consultar un proveedor alternativo si está habilitado.
3.  Validar vigencia, cobertura, integridad y tipo de feed.
4.  Permitir su uso solo si cumple las condiciones configuradas.
5.  Informar el cambio y registrar el evento.
6.  Bloquear el uso operativo si la fuente alternativa no cumple
    requisitos.

Un proveedor de datos alternativo no reemplaza al broker. Si Alpaca
Trading API no está disponible, no se enviarán órdenes a otro proveedor
como mecanismo de respaldo automático.

## 9. Perfiles de usuario y permisos

  -----------------------------------------------------------------------
  Perfil                              Permisos
  ----------------------------------- -----------------------------------
  Administrador                       Configurar proveedores, parámetros
                                      y seguridad

  Analista                            Consultar mercado, noticias,
                                      históricos y simulaciones

  Trader                              Crear planes, aprobar operaciones y
                                      consultar resultados

  Auditor                             Consultar trazabilidad y registros,
                                      sin modificar operaciones
  -----------------------------------------------------------------------

Una misma persona podrá tener todos los perfiles en la primera
implementación, pero se mantendrán separadas las acciones de
configuración, análisis y aprobación.

## 10. Requisitos no funcionales

  -----------------------------------------------------------------------
  Código                  Característica          Requisito
  ----------------------- ----------------------- -----------------------
  RNF-01                  Seguridad               Credenciales protegidas
                                                  y separadas por entorno

  RNF-02                  Disponibilidad          Detectar fallos y
                                                  degradaciones de
                                                  proveedores

  RNF-03                  Rendimiento             Responder según tiempos
                                                  y límites del proveedor

  RNF-04                  Escalabilidad           Agregar proveedores sin
                                                  modificar el núcleo

  RNF-05                  Mantenibilidad          Separar dominio,
                                                  integración, calidad y
                                                  ejecución

  RNF-06                  Observabilidad          Registrar errores,
                                                  métricas, eventos y
                                                  tiempos

  RNF-07                  Trazabilidad            Reconstruir el origen
                                                  de señales y
                                                  operaciones

  RNF-08                  Confiabilidad           Evitar datos inválidos
                                                  o vencidos en
                                                  operaciones

  RNF-09                  Portabilidad            Ejecutar componentes
                                                  mediante Docker

  RNF-10                  Recuperación            Recuperar estado desde
                                                  broker y registros

  RNF-11                  Pruebas                 Pruebas unitarias, de
                                                  integración y contratos

  RNF-12                  Privacidad              No exponer claves,
                                                  tokens ni información
                                                  sensible en logs
  -----------------------------------------------------------------------

Los objetivos de rendimiento se definirán con pruebas reales y
considerando los límites de cada API. No se debe prometer latencia de
tiempo real sin considerar suscripción y tipo de feed.

## 11. Datos e información administrada

  Entidad                   Información administrada
  ------------------------- --------------------------------------------
  Instrument                Identificación de instrumentos financieros
  Provider                  Proveedores y configuración
  Provider Health           Estado y disponibilidad
  Market Quote              Cotizaciones recibidas
  Market Bar                Velas históricas y de mercado
  Data Quality Event        Errores y advertencias de calidad
  Provider Reconciliation   Comparaciones entre fuentes
  Financial Fact            Datos fundamentales
  Market News               Noticias y eventos
  Trading Signal            Señales generadas
  Trade Plan                Planes de entrada y salida
  Risk Event                Eventos de riesgo
  Account                   Información de cuentas
  Position                  Posiciones de cartera
  Order                     Órdenes enviadas
  Execution                 Ejecuciones confirmadas
  Approval Record           Aprobaciones del usuario
  Strategy Run              Ejecuciones de simulaciones

Cada dato recibido deberá identificarse por ID, instrumento, proveedor,
timestamp de origen y recepción, tipo de feed y dato, estado de calidad
y versión de normalización.

Cada señal deberá referenciar los datos utilizados y cada orden deberá
referenciar la señal o el plan que la originó.

## 12. Casos de uso principales

### CU-01. Consultar información de un instrumento

**Actor:** Analista o Trader.\
**Objetivo:** consultar información actual e histórica.

1.  El usuario ingresa el símbolo.
2.  El sistema consulta el proveedor principal.
3.  Recibe y normaliza la información.
4.  Ejecuta validaciones de calidad.
5.  Consulta fuentes secundarias cuando corresponda.
6.  Presenta resultados, procedencia y calidad.

**Resultado:** información del instrumento con fuentes, timestamps y
estado de calidad.

### CU-02. Evaluar calidad de datos

**Actor:** Sistema.\
**Objetivo:** determinar si los datos son confiables para el uso
solicitado.

1.  Recibir datos.
2.  Comprobar campos obligatorios.
3.  Validar valores numéricos.
4.  Calcular antigüedad.
5.  Verificar coherencia.
6.  Comparar fuentes cuando corresponda.
7.  Calcular puntuación y estado.
8.  Registrar resultado.

**Resultado:** datos clasificados y disponibles o restringidos según las
reglas.

### CU-03. Buscar oportunidades

**Actor:** Trader.

1.  Configurar filtros.
2.  Obtener universo de instrumentos.
3.  Consultar datos de mercado.
4.  Validar calidad.
5.  Aplicar criterios del scanner.
6.  Ordenar resultados.
7.  Presentar candidatos y advertencias.

**Resultado:** lista de candidatos, sin ejecutar operaciones.

### CU-04. Generar plan de operación

**Actor:** Trader.

1.  Seleccionar instrumento.
2.  Consultar datos válidos.
3.  Evaluar estrategia.
4.  Calcular entrada, stop-loss y take-profit.
5.  Calcular tamaño de posición.
6.  Ejecutar reglas de riesgo.
7.  Generar y presentar el plan con fuentes y calidad.

**Resultado:** plan documentado y pendiente de aprobación.

### CU-05. Ejecutar orden en Alpaca

**Actor:** Trader.

1.  Consultar el plan.
2.  Revalidar datos y riesgo.
3.  Solicitar aprobación explícita.
4.  Recibir aprobación.
5.  Enviar orden a Alpaca.
6.  Recibir identificador de orden.
7.  Consultar actualizaciones.
8.  Registrar ejecución confirmada o rechazo.
9.  Actualizar posiciones.

**Resultado:** operación registrada y sincronizada con el broker.

### CU-06. Simular estrategia

**Actor:** Analista o Trader.

1.  Seleccionar estrategia y período.
2.  Configurar parámetros.
3.  Validar datos.
4.  Ejecutar simulación.
5.  Calcular indicadores.
6.  Presentar resultados y advertencias.
7.  Guardar ejecución para comparaciones.

**Resultado:** informe reproducible de resultados históricos.

## 13. Interfaces funcionales esperadas

La solución podrá utilizarse inicialmente mediante Claude Skills y MCP,
con posibilidad de incorporar una interfaz web.

Vistas o experiencias funcionales:

1.  **Panel de proveedores:** disponibilidad, estado, latencia, errores
    y feed.
2.  **Panel de calidad:** puntuación, estado, anomalías y discrepancias.
3.  **Scanner:** filtros, instrumentos candidatos, indicadores y
    calidad.
4.  **Detalle de instrumento:** cotizaciones, velas, noticias e
    históricos.
5.  **Plan de trading:** entrada, stop-loss, objetivo, riesgo, fuentes y
    aprobación.
6.  **Ejecución:** órdenes, estados, ejecuciones y posiciones
    sincronizadas.
7.  **Time Machine:** configuración, resultados y comparación de
    estrategias.
8.  **Auditoría:** historial de señales, aprobaciones y operaciones.

Los datos deberán identificar claramente si son actuales, históricos o
ilustrativos.

## 14. Tecnologías y componentes de referencia

Esta propuesta es una referencia de implementación, no una restricción
funcional.

  Componente          Tecnología        Responsabilidad
  ------------------- ----------------- -----------------------------
  Lenguaje            Python 3.12       Lógica e integración
  Validación          Pydantic v2       Contratos y estructuras
  Cliente Alpaca      alpaca-py         Mercado y operaciones
  HTTP                httpx             APIs externas
  Procesamiento       Polars / Pandas   Análisis de datos
  Base de datos       PostgreSQL        Información persistente
  Caché               Redis             Datos temporales y estado
  Históricos          Parquet           Almacenamiento analítico
  API                 FastAPI           Servicios internos
  Pruebas             Pytest            Validación automatizada
  Contenedores        Docker Compose    Despliegue
  Calidad de código   Ruff              Análisis estático y formato

### 14.1 Organización lógica del proyecto

``` text
day-trader-skill/
├── trader-scanner/
├── trader-news/
├── trader-entry/
├── trader-exit/
├── trader-timemachine/
├── trader-risk/
├── trader-budget/
├── trader-broker/
├── trader-alerts/
├── trader-analyst/
├── trader-pelosi/
├── trader-data-quality/
├── src/
│   └── daytrader/
│       ├── core/
│       ├── domain/
│       ├── providers/
│       │   ├── market_data/
│       │   ├── fundamentals/
│       │   ├── news/
│       │   └── universe/
│       ├── data_quality/
│       ├── application/
│       ├── execution/
│       ├── infrastructure/
│       └── interfaces/
├── config/
│   ├── providers.yaml
│   ├── data-quality.yaml
│   ├── risk.yaml
│   └── execution.yaml
├── data/
│   ├── raw/
│   ├── normalized/
│   ├── historical/
│   └── fixtures/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contracts/
│   ├── data_quality/
│   ├── backtesting/
│   └── execution/
├── docker/
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

**Criterio de diseño:** conservar los módulos originales y agregar
componentes compartidos, en lugar de reemplazar todo el repositorio. Los
módulos funcionales deben consumir contratos internos comunes para
evitar duplicación de lógica.

## 15. Plan de implementación

Estimación inicial sujeta a auditoría del código existente y
disponibilidad de APIs.

  -----------------------------------------------------------------------
  Fase                    Actividades             Estimación
  ----------------------- ----------------------- -----------------------
  1\. Auditoría           Revisar Skills,         3--5 días
                          dependencias, Alpaca y  
                          acoplamientos           

  2\. Multi-proveedor     Contratos, Alpaca,      1--2 semanas
                          Massive, Yahoo y SEC    

  3\. Calidad             Validaciones,           1--2 semanas
                          puntuación, estados y   
                          reconciliación          

  4\. Persistencia        PostgreSQL, Redis,      1 semana
                          Parquet y auditoría     

  5\. Alpaca Trading      Cuenta, posiciones,     1 semana
                          órdenes Paper y         
                          aprobaciones            

  6\. Núcleo de trading   Adaptar Scanner, Entry, 1 semana
                          Exit, Risk y Time       
                          Machine                 

  7\. Skills y MCP        Adaptar Skills e        3--5 días
                          integrar Data Quality   

  8\. Estabilización      Pruebas, contingencia,  1 semana
                          documentación y         
                          despliegue              
  -----------------------------------------------------------------------

**Duración estimada total:** 7--9 semanas.

### 15.1 Entregables por fase

-   Fase 1: informe de auditoría y mapa de dependencias.
-   Fase 2: proveedores integrados y contratos normalizados.
-   Fase 3: motor de calidad y reporte de reconciliación.
-   Fase 4: persistencia, históricos y trazabilidad.
-   Fase 5: integración Paper Trading con controles.
-   Fase 6: módulos de análisis adaptados.
-   Fase 7: Skills y MCP integrados.
-   Fase 8: pruebas, documentación y versión candidata.

## 16. Criterios de aceptación

  -----------------------------------------------------------------------
  Código                  Criterio                Evidencia esperada
  ----------------------- ----------------------- -----------------------
  CA-01                   Consulta Alpaca Market  Respuesta normalizada
                          Data                    

  CA-02                   Incorpora fuente        Consulta y comparación
                          secundaria              

  CA-03                   Conserva procedencia    Proveedor y timestamps

  CA-04                   Identifica datos        Pruebas de validación
                          inválidos               

  CA-05                   Restringe datos         Pruebas con timestamps
                          vencidos                antiguos

  CA-06                   Identifica diferencias  Reporte de
                          entre fuentes           reconciliación

  CA-07                   Scanner utiliza datos   Resultados con calidad
                          validados               

  CA-08                   Señales incluyen        Relación entre señal y
                          trazabilidad            datos

  CA-09                   Riesgo calcula          Pruebas de cálculo y
                          posiciones              límites

  CA-10                   Órdenes requieren       Rechazo sin
                          aprobación              autorización

  CA-11                   Operaciones Paper se    Estados y ejecuciones
                          sincronizan             Alpaca

  CA-12                   Time Machine reproduce  Registro de estrategia
                          resultados              y datos

  CA-13                   Conserva auditoría      Historial de señales y
                                                  operaciones

  CA-14                   Gestiona caída de       Prueba de contingencia
                          proveedores             y bloqueo seguro
  -----------------------------------------------------------------------

### 16.1 Pruebas críticas obligatorias

1.  Alpaca deja de responder y Massive está disponible.
2.  Alpaca responde con datos antiguos.
3.  Dos proveedores reportan valores incompatibles.
4.  La suscripción no permite acceder al feed solicitado.
5.  Se intenta generar una señal con datos INVALID.
6.  Se intenta ejecutar una operación sin aprobación.
7.  Alpaca recibe una orden, pero la respuesta se pierde; el sistema
    debe evitar duplicarla.
8.  Una orden es parcialmente ejecutada.
9.  La conexión se interrumpe mientras existe una orden pendiente.
10. El sistema se reinicia y debe recuperar el estado real de las
    posiciones.

El sistema debe manejar estados intermedios y no asumir que toda orden
enviada se ejecuta completamente.

## 17. Presupuesto referencial

Los siguientes valores son referencias de planes publicados y deben
verificarse antes de contratar.

  Servicio                     Alternativa           Costo mensual referencial
  ---------------------------- ------------------- ---------------------------
  Alpaca Market Data           Basic                                     USD 0
  Alpaca Market Data           Algo Trader Plus                         USD 99
  Massive                      Basic                                     USD 0
  Massive                      Starter                                  USD 29
  Massive                      Developer                                USD 79
  Massive                      Advanced                                USD 199
  SEC EDGAR                    Acceso público                            USD 0
  Nasdaq Trader                Listados públicos                         USD 0
  PostgreSQL                   Autoadministrado              USD 0 de licencia
  Redis                        Autoadministrado              USD 0 de licencia
  VPS                          Servidor básico                      USD 20--50
  Almacenamiento y respaldos   Según consumo                         USD 5--15

### 17.1 Escenarios

**Escenario A. Desarrollo y validación --- USD 20--60/mes**

-   Alpaca Basic.
-   Massive Basic.
-   Yahoo Finance auxiliar.
-   SEC EDGAR.
-   Servidor y almacenamiento básico.

**Escenario B. Investigación avanzada --- USD 120--180/mes**

-   Alpaca Algo Trader Plus.
-   Massive Starter o Developer.
-   Históricos y fuentes secundarias.
-   Infraestructura básica.

**Escenario C. Datos de mercado más completos --- USD 320--380/mes**

-   Alpaca Algo Trader Plus: USD 99.
-   Massive Advanced: USD 199.
-   VPS: USD 20--50.
-   Respaldos: USD 5--15.

**Restricción de licenciamiento:** Massive Advanced tiene condiciones de
uso para usuarios individuales no profesionales. No debe presupuestarse
como una suscripción válida para cualquier actividad comercial. Deben
verificarse licencias, elegibilidad y derechos de uso antes de adoptar
una arquitectura de producción.

**Recomendación:** iniciar con el escenario A y contratar servicios de
pago solo cuando las limitaciones de cobertura, latencia o históricos
afecten demostrablemente las pruebas.

## 18. Riesgos del proyecto y medidas de control

  -----------------------------------------------------------------------
  Riesgo                  Consecuencia            Medida de control
  ----------------------- ----------------------- -----------------------
  Dependencia de un       Pérdida de información  Arquitectura
  proveedor                                       multi-proveedor

  Datos retrasados        Señales incorrectas     Control de vigencia

  Diferencias de mercado  Falsas discrepancias    Reconciliación
                                                  contextual

  Límites de API          Interrupción de         Caché y control de
                          consultas               consumo

  Errores de ejecución    Órdenes duplicadas o    Idempotencia y
                          inconsistentes          conciliación

  Errores de estrategia   Pérdidas operativas     Gestión de riesgo

  Sesgo en backtesting    Resultados engañosos    Walk-forward y pruebas
                                                  fuera de muestra

  Exposición de           Acceso no autorizado    Secretos protegidos
  credenciales                                    

  Licencias de datos      Incumplimiento          Verificación de
                          contractual             derechos de uso
  -----------------------------------------------------------------------

## 19. Evolución futura

  -----------------------------------------------------------------------
  Versión                             Funcionalidad prevista
  ----------------------------------- -----------------------------------
  V2.1                                Panel web de mercado y calidad de
                                      datos

  V2.2                                Más proveedores de noticias y
                                      análisis fundamental

  V2.3                                Gestión avanzada de portafolio y
                                      métricas de exposición

  V2.4                                Evaluación y comparación de
                                      estrategias automatizadas

  V3.0                                Motor de estrategias con ejecución
                                      semiautomática y controles
                                      avanzados

  V3.1                                Modelos de IA para clasificación de
                                      eventos y análisis de contexto
  -----------------------------------------------------------------------

Estas funcionalidades no deben retrasar la implementación del núcleo de
calidad de datos y ejecución segura.

## 20. Glosario

  -----------------------------------------------------------------------
  Término                             Significado
  ----------------------------------- -----------------------------------
  Broker                              Intermediario que permite comprar y
                                      vender instrumentos financieros

  Market Data                         Información de mercado: precios,
                                      cotizaciones y transacciones

  Feed                                Canal o cobertura de datos
                                      utilizada para recibir información

  IEX                                 Información procedente de una bolsa
                                      estadounidense individual

  SIP                                 Consolidación de información de
                                      diferentes bolsas estadounidenses

  Quote                               Cotización de compra y venta

  Trade                               Transacción ejecutada en el mercado

  Bar                                 Agrupación de información de
                                      mercado en un intervalo temporal

  Slippage                            Diferencia entre precio esperado y
                                      precio de ejecución

  Stop-loss                           Nivel definido para limitar
                                      pérdidas

  Take-profit                         Nivel objetivo para cerrar una
                                      operación con beneficio

  Backtesting                         Evaluación de una estrategia con
                                      datos históricos

  Paper Trading                       Simulación de operaciones sin
                                      utilizar dinero real

  Reconciliation                      Comparación de información para
                                      detectar diferencias

  Data Quality                        Evaluación de calidad y
                                      confiabilidad de los datos

  Look-ahead bias                     Uso accidental de información
                                      futura en una simulación

  Survivorship bias                   Sesgo por analizar únicamente
                                      instrumentos que sobrevivieron o
                                      siguen disponibles

  Idempotencia                        Propiedad que evita repetir una
                                      acción al procesar varias veces la
                                      misma solicitud
  -----------------------------------------------------------------------

## 21. Decisiones pendientes para cerrar la especificación

Estas decisiones deben confirmarse antes de convertir la especificación
en tareas técnicas definitivas.

  -----------------------------------------------------------------------
  Decisión                Alternativas            Recomendación inicial
  ----------------------- ----------------------- -----------------------
  Base de datos           PostgreSQL + Redis +    PostgreSQL + Redis +
                          Parquet / solo          Parquet
                          PostgreSQL              

  Feed principal          SIP / IEX /             SIP sujeto a
                          configurable por        suscripción
                          entorno                 

  Ejecución inicial       Paper / Paper con Live  Paper con Live
                          bloqueado               bloqueado

  Interfaz                Claude Skills + MCP /   Claude Skills + MCP
                          Web / ambas             inicialmente

  Presupuesto             Minimizado / intermedio Flexible, escalonado
                          / flexible              

  Noticias                Opcional / desde el     Opcional y progresivo
                          inicio                  
  -----------------------------------------------------------------------

## 22. Recomendación final

La mayor mejora de esta evolución no será simplemente incorporar Alpaca,
sino establecer una base de inteligencia de mercado sustentada en datos
identificables, comparables y validados.

Secuencia recomendada:

1.  Auditar el repositorio original: conservar lo que funciona y
    detectar dependencias actuales.
2.  Implementar la capa multi-source: Alpaca, Massive y Yahoo Finance
    bajo contratos comunes.
3.  Desarrollar Trader Data Quality Engine: convertir la calidad de
    datos en una condición obligatoria para el análisis.
4.  Integrar Alpaca Trading: comenzar exclusivamente con Paper Trading y
    controles de aprobación.
5.  Adaptar las Skills existentes: evitar duplicar lógica y centralizar
    reglas compartidas.
6.  Validar con pruebas históricas y operaciones simuladas antes de
    considerar operaciones reales.

**Criterio de éxito:** la V2 debe poder explicar de dónde provino cada
dato, si era válido en el momento de utilizarlo, cómo influyó en una
señal y qué ocurrió cuando se generó una orden.

### Siguiente entregable lógico

La especificación técnica: arquitectura de componentes, contratos de
APIs, modelo de datos, configuración, seguridad y casos de prueba.
Después deberá realizarse la auditoría del repositorio para convertir
esta especificación en un plan de desarrollo ejecutable.

------------------------------------------------------------------------

**Fin del documento.**
