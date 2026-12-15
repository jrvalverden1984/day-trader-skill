# Especificación funcional

## `day-trader-skill` V2.1: datos multi-fuente (Yahoo + Alpaca) y broker seleccionable (Alpaca o Interactive Brokers)

**Versión:** 1.0 (borrador para validación)\
**Fecha:** 14 de diciembre de 2026\
**Base:** repositorio `day-trader-skill` v2.0.0 (11 skills)\
**Relación con otros documentos:** acota, para esta iteración, a
`Especificacion_Funcional_Day_Trader_Skill_V2.md`. Aquella especificación queda como
visión a largo plazo; esta es la parte que se implementa ahora.

---

## 1. Objetivo

Hacer **dos mejoras** a las skills existentes, sin reescribir el repositorio:

1. **Datos de mercado multi-fuente.** Hoy casi todo el análisis depende de Yahoo
   Finance (endpoint no oficial). Se agrega **Alpaca Market Data** como fuente
   igual o mejor, de modo que Yahoo deje de ser la única. Cada dato indica de qué
   fuente salió, y las skills pueden usar una, la otra, o contrastar ambas.
2. **Broker seleccionable.** El usuario elige **Alpaca** o **Interactive Brokers
   (IBKR)** con un solo ajuste de configuración, y todo el flujo de órdenes
   (ticket, aprobación, cierre del día) funciona con cualquiera de los dos.

### 1.1 Fuera de alcance

- Persistencia en PostgreSQL/Redis, Docker, FastAPI, panel web (spec V2 amplia).
- Proveedores adicionales (Massive, Benzinga). La capa se diseña para admitirlos
  después, pero no se implementan.
- IBKR como fuente de **datos** (exige suscripciones de pago y sesión de gateway).
  IBKR se usa solo como broker.
- Operar con dinero real. Paper sigue siendo el modo por defecto.
- Opciones, futuros, cripto, margen, venta en corto (siguen apagados por defecto).
- Cambiar el comportamiento de SEC EDGAR, Nasdaq Trader y House Clerk
  (`trader-analyst`, `trader-pelosi`, universo del scanner): no tienen alternativa
  en Alpaca y no cambian.

## 2. Situación actual (verificada en el código)

| Hecho | Dónde |
| --- | --- |
| Cada script que necesita precios trae sus propios datos con `urllib`, sin código compartido: 8 funciones de descarga distintas | `scan.py:229`, `entry.py:256`, `exit.py:340`, `timemachine.py:197`, `alerts.py:253`, `news.py:183` |
| El precio viene de Yahoo (`query1/2.finance.yahoo.com`); `alerts.py` además admite Stooq | `scan.py:83`, `alerts.py:63,196` |
| Cada script parsea el JSON de Yahoo por su cuenta (`parse_chart`, `parse_spark`, `parse_bars`) | `entry.py:302`, `news.py:291`, `scan.py:298,319`, `timemachine.py:271` |
| Alpaca solo se usa como broker, vía su servidor MCP; los scripts no le piden datos | `trader-broker/SKILL.md` |
| `ticket.py` nunca habla con el broker: genera el ticket y el JSON exacto de `place_stock_order`, que es de Alpaca (`ALPACA_FIELDS`) | `ticket.py:44,147,169` |
| IBKR ya está descrito como "Setup B" (conector verificado en el directorio de Claude, que solo **redacta** instrucciones que el usuario aprueba en IBKR) y existe `"broker": "ibkr"` en config, pero el ticket, el cierre (`flatten`) y la lectura de posiciones solo están definidos para Alpaca | `SKILL.md:127-136, 163-172` |
| Los tests corren offline con fixtures reales de Yahoo y reproducen los números del ejemplo TSLA | `tests/` |

**Consecuencia:** la mejora de datos exige primero **centralizar** la descarga y el
parseo en un solo lugar; la mejora de broker exige **abstraer** lo que hoy está
escrito en términos de Alpaca.

## 3. Principios de diseño

1. **Compatibilidad hacia atrás.** Sin credenciales de Alpaca, todo funciona
   exactamente como hoy (Yahoo). Los tests existentes siguen pasando sin cambios
   en sus números esperados.
2. **Sin dependencias.** Solo librería estándar de Python (3.8+), igual que ahora.
   Nada que instalar con pip.
3. **Un solo lugar para los datos.** Ninguna skill vuelve a llamar a Yahoo ni a
   Alpaca directamente; todas piden barras o cotizaciones al módulo común.
4. **Procedencia visible.** Todo dato lleva su fuente, su feed y su hora. Nunca se
   mezclan datos de fuentes distintas en una misma serie sin decirlo.
5. **Sin cambios silenciosos.** Si se cae una fuente y se usa otra, o si cambia el
   feed (por ejemplo de SIP a IEX), se avisa en la salida.
6. **La seguridad de órdenes no se debilita.** Siguen las tres puertas de
   `trader-broker` (riesgo PASS, "yes" explícito, "Allow once"). Las llaves de
   datos son de solo lectura y jamás se piden ni se muestran en el chat.

## 4. Mejora 1: datos de mercado multi-fuente

### 4.1 Nuevo módulo compartido

Se agrega una carpeta `trader-data/` con `SKILL.md` y `marketdata.py` (librería
estándar). Es una skill más (la 12.ª) para que `cp -r trader-* ~/.claude/skills/`
y la instalación como plugin la copien junto con las demás. Los scripts la
importan buscando la carpeta hermana (`../trader-data/`). Si no la encuentran,
usan su descarga de Yahoo actual como respaldo y lo avisan en una línea.

> Impacto: `tests/test_repo.py` fija hoy "exactamente 11 carpetas". Hay que
> actualizarlo a 12, junto con el texto "11 skills" de README y `plugin.json`.

### 4.2 Requisitos funcionales

| Código | Requisito | Prioridad |
| --- | --- | --- |
| DAT-01 | `marketdata.py` expone una interfaz única: `bars(symbol, interval, range/start-end)`, `latest(symbols)` (cotización/último precio) y `snapshots(symbols)` (varios símbolos por llamada, para el scanner). | Alta |
| DAT-02 | Dos adaptadores: **Yahoo** (mueve aquí el código actual sin cambiar su resultado) y **Alpaca** (REST de datos `data.alpaca.markets`, solo lectura). Un tercero (Stooq) se conserva para alertas. | Alta |
| DAT-03 | Todos devuelven la misma estructura normalizada (4.3). Las skills dejan de conocer el formato de cada API. | Alta |
| DAT-04 | Selección de fuente por configuración y por opción de línea de comandos `--source auto\|alpaca\|yahoo\|compare`. Valor por defecto: `auto`. | Alta |
| DAT-05 | `auto` = Alpaca si hay llaves y responde; si no, Yahoo, **con aviso** de qué fuente se usó y por qué. | Alta |
| DAT-06 | `compare` consulta ambas y muestra la diferencia (4.5). Es solo informativo: la serie usada en cálculos es la de la fuente principal elegida. | Media |
| DAT-07 | El feed de Alpaca (`iex` o `sip`) es configurable. El módulo **no** cae de `sip` a `iex` por su cuenta: si `sip` no está permitido por el plan, falla con un mensaje claro o pide que el usuario cambie el ajuste (RN-D2). | Alta |
| DAT-08 | Credenciales de Alpaca solo desde variables de entorno (`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, mismos nombres que usa el servidor MCP). Nunca desde `trader/config.json`, nunca impresas, nunca en el chat. | Alta |
| DAT-09 | Validación mínima de cada serie antes de usarla (4.4). Una serie con regla crítica incumplida no alimenta entradas ni señales. | Alta |
| DAT-10 | Paginación de Alpaca para series largas (Time Machine pide 60 sesiones de 5 min), respetando los límites de consulta del plan, con pausas y reintentos. | Alta |
| DAT-11 | Las salidas (`--json` y texto) y los archivos de `trader/` (`watchlist.json`, `plan.json`, etc.) incluyen el campo `source` y, para Alpaca, `feed`. | Alta |
| DAT-12 | Modo `--offline PATH` y fixtures siguen funcionando para ambas fuentes: ninguna prueba toca la red. | Alta |

### 4.3 Estructura normalizada

Barra: `symbol, ts (UTC, epoch o ISO), open, high, low, close, volume, interval`.\
Metadatos de la serie: `source` ("yahoo" | "alpaca"), `feed` ("iex" | "sip" | null),
`adjusted` (bool), `fetched_at`, `session` (premarket, regular, afterhours).\
Cotización: `symbol, bid, ask, last, ts, fetched_at, source, feed`.

Las horas se guardan en UTC y se muestran en hora de Nueva York, igual que hoy.

### 4.4 Validación de datos (versión acotada del motor de calidad)

Reglas **críticas** (incumplirlas = serie INVALID, no se usa para entrar):

1. Precios numéricos y positivos.
2. En cada barra, máximo ≥ mínimo, y apertura y cierre dentro del rango.
3. Volumen no negativo.
4. Marcas de tiempo válidas, crecientes y alineadas al intervalo pedido.

Regla de **vigencia** (incumplirla = STALE): la última barra o cotización no puede
tener más antigüedad que el umbral configurable (por defecto 2 intervalos en
sesión regular). Una serie STALE sirve para análisis histórico pero **no** para
disparar `trader-entry` ni `trader-alerts`.

Salida: un estado por serie (`OK`, `STALE`, `INVALID`) y una nota corta con el
motivo. No hay puntaje 0-100 en esta iteración.

### 4.5 Modo comparar (`--source compare`)

Compara solo cosas comparables: mismo símbolo, mismo intervalo, mismas barras
cerradas. Informa, por barra y en resumen, la diferencia absoluta y porcentual
del cierre, y cuántas barras faltan en cada fuente. Umbral de aviso configurable
(por defecto 0,5 % en el cierre).

Advertencia obligatoria en la salida: **IEX es una sola bolsa** y su volumen es
una fracción del consolidado; Yahoo suele mostrar datos consolidados. Diferencias
de precio y, sobre todo, de volumen entre ambos son esperables y no son un error.
No se comparan una última operación con el punto medio de bid/ask.

### 4.6 Qué skills cambian

| Skill | Cambio |
| --- | --- |
| `trader-scanner` | El escaneo diario y el de opening-range usan `snapshots` y `bars` del módulo. El universo sigue viniendo de Nasdaq Trader. `watchlist.json` registra `source`/`feed`. Los filtros de volumen mínimo se evalúan sobre la fuente usada y se advierte si es IEX. |
| `trader-entry` | Barras de 5 min y 1 min vía módulo. No dispara con series STALE o INVALID. |
| `trader-exit` | Referencias de precio y rangos vía módulo; `plan.json` guarda la fuente. |
| `trader-timemachine` | 60 sesiones de 5 min vía módulo. **Aviso:** los resultados cambian con la fuente. El informe y `--write` registran fuente y feed para poder reproducirlos. |
| `trader-alerts` | Último precio vía módulo (Alpaca o Yahoo; Stooq se mantiene como opción). |
| `trader-news` | Solo la parte "cuánto se movió hoy" usa el módulo. Titulares y 8-K siguen igual. |
| `trader-budget`, `trader-risk` | Leen precios de `trader/prices.json` o del módulo; sin cambios de reglas. |
| `trader-analyst`, `trader-pelosi` | Sin cambios. |

### 4.7 Reglas de negocio de datos

- **RN-D1.** Todo dato conserva su fuente y su feed hasta el final del flujo.
- **RN-D2.** Nunca se cambia de feed (SIP→IEX) ni de fuente sin avisar en la salida.
- **RN-D3.** Un dato INVALID no alimenta entradas ni alertas de disparo.
- **RN-D4.** Un dato STALE no se usa para decidir una entrada.
- **RN-D5.** Si fallan todas las fuentes, el comando termina con un mensaje claro
  de una línea y código de salida distinto de 0 (como hace hoy el scanner). Nunca
  se inventan ni se rellenan datos.
- **RN-D6.** Un resultado de simulación declara con qué fuente se calculó.

## 5. Mejora 2: broker seleccionable (Alpaca o IBKR)

### 5.1 Configuración

`trader/config.json`: `"broker": "alpaca" | "ibkr"`, por defecto `"alpaca"`
(compatibilidad). `"paper": true` por defecto en ambos. Cambiar a real sigue
siendo decisión del usuario en su propia configuración; ninguna skill lo hace.

### 5.2 Diferencia real entre los dos brokers

| Aspecto | Alpaca | IBKR |
| --- | --- | --- |
| Cómo se conecta Claude | Servidor MCP oficial en Claude Desktop, con llaves del usuario | Conector verificado del directorio de Claude, con inicio de sesión del usuario en IBKR |
| Qué puede hacer Claude | Llamar `place_stock_order` (con "Allow once") | **Solo redactar** la instrucción; el usuario la aprueba dentro de IBKR |
| Puertas de aprobación | 3 (riesgo, "yes", "Allow once") | 3 + la aprobación final en IBKR |
| Órdenes bracket | Sí, con parámetros propios | **Por verificar** en las herramientas reales del conector |
| Leer posiciones y órdenes abiertas | `get_open_position`, `get_orders` | **Por verificar**: nombres y alcance de las herramientas del conector |

> Los nombres exactos de las herramientas del conector de IBKR no están
> documentados en este repositorio. Se confirman en la fase 1 (sección 8)
> conectándolo en modo paper, antes de escribir código dependiente de ellos.

### 5.3 Requisitos funcionales

| Código | Requisito | Prioridad |
| --- | --- | --- |
| BRK-01 | `ticket.py` lee `broker` de la configuración y genera el ticket según el broker. Para Alpaca, el mismo JSON de hoy (sin cambios). Para IBKR, la instrucción en el formato que acepte el conector. | Alta |
| BRK-02 | El texto del ticket muestra el broker y la cuenta (`PAPER` / `LIVE`) en la primera línea, igual que hoy muestra "PAPER account, Alpaca". | Alta |
| BRK-03 | La orden bracket (entrada + stop + objetivo) se traduce a cada broker. Si el broker/conector no admite bracket, el ticket lo dice y propone la alternativa (entrada y luego órdenes de salida separadas), sin enviarla por su cuenta. | Alta |
| BRK-04 | El cierre del día (`flatten`) usa la lectura de posiciones y de órdenes abiertas del broker elegido. Cancelar las órdenes bracket pendientes antes de vender sigue siendo un paso aprobado. | Alta |
| BRK-05 | `trader-risk` aplica exactamente las mismas reglas con ambos brokers. Las comprobaciones propias del formato de Alpaca (notional, bracket solo con acciones enteras) se aplican según el broker activo. | Alta |
| BRK-06 | `trader/state/broker.json` registra el broker de cada orden. La huella (fingerprint) de la orden incluye el broker, para que un PASS de un broker no valga para el otro. | Alta |
| BRK-07 | `trader-broker/SKILL.md` documenta ambas configuraciones de forma paralela (A: Alpaca, B: IBKR) incluyendo el flujo de aprobación de cada una, y un ejemplo de ticket para cada una. | Media |
| BRK-08 | Un cambio de broker en configuración invalida los PASS de riesgo previos (hay que volver a ejecutar `trader-risk`). | Media |

### 5.4 Qué no cambia (invariantes de seguridad)

- Solo `trader-broker` puede conducir a una orden.
- Sin PASS de riesgo de hoy para esa orden exacta, sin "yes" explícito del usuario,
  o sin "Allow once", no hay orden.
- Una orden por pregunta; nunca "yes a todo"; nunca desde tareas programadas.
- Nunca se pide, lee ni repite una llave o contraseña.
- Una orden de cierre nunca queda bloqueada por límites de entrada (salir siempre
  debe ser posible).
- `ticket.py` sigue sin conectarse a ningún broker.

## 6. Configuración nueva

Ejemplo (`trader/config.json`, solo valores no secretos):

```json
{
  "broker": "alpaca",
  "paper": true,
  "data": {
    "source": "auto",
    "alpaca_feed": "iex",
    "stale_after_intervals": 2,
    "compare_warn_pct": 0.5
  }
}
```

Variables de entorno: `ALPACA_API_KEY`, `ALPACA_SECRET_KEY` (solo lectura de
datos en el script; el servidor MCP las usa en su propio archivo de
configuración). Se agrega un `config.example.json` actualizado; `.env` y llaves
nunca se versionan.

## 7. Criterios de aceptación

| Código | Criterio | Evidencia |
| --- | --- | --- |
| CA-01 | Sin llaves de Alpaca, todas las skills producen los mismos resultados que en v2.0. | Los 11 archivos de tests actuales pasan sin cambiar números esperados. |
| CA-02 | Con `--source alpaca`, scanner, entry, exit, timemachine y alerts obtienen sus datos de Alpaca. | Pruebas offline con fixtures de Alpaca. |
| CA-03 | Toda salida y archivo de estado indica `source` y, para Alpaca, `feed`. | Prueba que lee `watchlist.json` y `plan.json`. |
| CA-04 | `--source compare` informa diferencias porcentuales y barras faltantes, con la advertencia IEX/consolidado. | Prueba con dos fixtures de la misma sesión. |
| CA-05 | Una serie con máximo < mínimo, precio ≤ 0 o volumen negativo se marca INVALID y no dispara una entrada. | Pruebas de validación. |
| CA-06 | Una serie con última barra vieja se marca STALE y no dispara alertas ni entradas. | Prueba con hora fijada (`--now`). |
| CA-07 | Si Alpaca no responde y la fuente es `auto`, se usa Yahoo con aviso; si es `alpaca`, falla con mensaje claro. | Pruebas con descarga simulada que falla. |
| CA-08 | Con `feed: sip` no permitido por el plan, el módulo no cae a `iex` en silencio. | Prueba con respuesta de error 403 simulada. |
| CA-09 | Ninguna llave aparece en salidas, logs ni archivos de `trader/`. | Prueba que busca el valor de una llave de prueba en todas las salidas. |
| CA-10 | `ticket.py` genera el ticket correcto con `broker: alpaca` (idéntico a hoy) y con `broker: ibkr`. | Pruebas de ticket para ambos brokers. |
| CA-11 | Un PASS de riesgo hecho con un broker no habilita el ticket del otro. | Prueba de huella con broker distinto. |
| CA-12 | `flatten` funciona con ambos brokers y no queda bloqueado por límites de entrada. | Pruebas de cierre para ambos. |
| CA-13 | `tests/test_repo.py` actualizado a 12 skills y la descripción del repo coincide en README y `plugin.json`. | Test del repositorio. |
| CA-14 | Ninguna prueba usa la red. | Ejecución de la suite sin conexión. |

### 7.1 Pruebas críticas obligatorias

1. Alpaca responde con barras de hace 2 horas en sesión regular (STALE).
2. Alpaca y Yahoo devuelven cierres que difieren más del umbral.
3. Alpaca devuelve 403 (plan sin acceso a SIP) o 429 (límite de consultas).
4. Respuesta con barra inválida (máximo < mínimo).
5. Faltan llaves de Alpaca con `source: alpaca`.
6. Cambio de `broker` entre el PASS de riesgo y la aprobación.
7. Orden aprobada para un broker no puede imprimirse como ticket del otro.
8. Time Machine con la misma semilla produce el mismo resultado con la misma fuente,
   y declara la fuente en el informe.

## 8. Plan de implementación

Estimación para una persona, sujeta a la fase 1.

| Fase | Actividades | Estimación |
| --- | --- | --- |
| 1. Verificación | Crear cuenta paper de Alpaca y confirmar su plan de datos (IEX/SIP, límites). Conectar el conector de IBKR en modo paper y registrar el nombre y los parámetros reales de sus herramientas (órdenes, bracket, posiciones). Confirmar el acceso desde Ecuador. Capturar fixtures reales de Alpaca. | 2-4 días |
| 2. Módulo de datos | `trader-data/marketdata.py`: adaptadores, normalización, validación, `compare`, configuración. Con pruebas propias. | 1-1,5 semanas |
| 3. Migración de skills | Cambiar scanner, entry, exit, timemachine, alerts y news al módulo, de a una, manteniendo los tests verdes en cada paso. | 1-1,5 semanas |
| 4. Broker seleccionable | Abstracción en `ticket.py`, huella con broker, ajustes en `trader-risk`, `trader-budget`, `SKILL.md` y pruebas. | 1 semana |
| 5. Cierre | README, `config.example.json`, `test_repo.py`, documentación del cambio de fuentes y de brokers. | 2-3 días |

**Total estimado: 3,5-4,5 semanas.** El mayor riesgo de plazo es la fase 1: si el
conector de IBKR no admite bracket o lectura de posiciones, la fase 4 se acota a
"entrada con aprobación en IBKR" y el resto se documenta como limitación.

## 9. Riesgos y controles

| Riesgo | Consecuencia | Control |
| --- | --- | --- |
| IEX no equivale al mercado consolidado (volumen y precios distintos a Yahoo) | Filtros de volumen del scanner y resultados del Time Machine cambian | Mostrar siempre fuente y feed; opción `compare`; documentar; permitir `sip` si el plan lo permite |
| Límites de consulta de Alpaca (plan gratuito) en el escaneo de miles de símbolos | Escaneo lento o incompleto | Usar `snapshots` por lotes, pausas y reintentos; Yahoo como respaldo explícito |
| Herramientas del conector de IBKR distintas de lo supuesto | Parte del flujo no automatizable | Fase 1 de verificación antes de codificar; degradar con aviso |
| Roturas en los tests actuales al refactorizar | Regresiones en cálculos | Migrar de a una skill; Yahoo produce resultados idénticos; no tocar números esperados |
| Llaves expuestas | Acceso no autorizado | Solo variables de entorno; prueba de no-fuga (CA-09); nada en archivos versionados |
| Endpoints no oficiales de Yahoo cambian | Fallo de la fuente de respaldo | El módulo aísla el parseo en un solo adaptador |
| Acceso a Alpaca/IBKR desde Ecuador | Imposible operar o abrir cuenta | Confirmarlo en la fase 1; las dos opciones de broker reducen la dependencia |

## 10. Decisiones pendientes

| Decisión | Alternativas | Recomendación |
| --- | --- | --- |
| Feed de Alpaca | `iex` (gratis) / `sip` (de pago o con retraso) | `iex` al inicio; `sip` si se contrata el plan |
| Fuente por defecto | `auto` (Alpaca, luego Yahoo) / `yahoo` | `auto` |
| Carpeta del módulo | Nueva skill `trader-data/` / copia en cada skill | Nueva skill `trader-data/` |
| Alcance de IBKR | Flujo completo / solo entrada con aprobación en IBKR | Definir tras la fase 1 |
| Stooq en alertas | Mantener / retirar | Mantener como tercera opción |

## 11. Criterio de éxito

Poner `"broker": "ibkr"` o `"alpaca"` y `--source alpaca` o `--source yahoo` en
cualquier skill debe funcionar sin tocar código, cada resultado debe decir de qué
fuente salió, y ninguna orden debe poder enviarse sin las mismas puertas de
seguridad que existen hoy.
