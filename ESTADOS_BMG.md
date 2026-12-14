# Estados de los pedidos POD en Bibliomanager (filial LAD)

Cómo es el flujo de estados de un pedido POD en Bibliomanager (BMG), qué estado manda V2.0 en cada momento, qué estados quedaron sin uso y cómo se edita la configuración si hay que cambiar algo.

Última revisión: **2026-12-14**. En esa fecha se renombraron dos estados y se rehizo la columna "Siguientes" de BMG para que refleje el flujo real (ver [Registro de cambios](#registro-de-cambios)).

---

## 1. Dónde vive la configuración

- **Web:** https://admin.bibliomanager.com → menú **Tablas** → **Estados de producción por Filial**, filial **LAD** (id de filial `128`, país Uruguay).
- **Configurar un estado:** botón **Configurar** de su fila, o directo:
  `https://admin.bibliomanager.com/status_filial.cfm?paso=3&filial=128&status_pedido=<ID>`
- Hace falta entrar con un usuario de BMG con permisos de administración.

### Columnas de la tabla

| Columna | Qué es |
|---|---|
| **ID** | Número del estado. Es lo que usa la API y lo que guarda V2.0 (`line_status_id`). **No cambia nunca.** |
| **Nombre genérico** | Nombre que le da BMG para todas las filiales. No se puede editar. |
| **Nombre en filial** | Nombre que le pusimos nosotros. Es el que ve la gente y el que devuelve la API en `LineStatus`. **Se edita.** |
| **Estado general** | En curso / Cerrado / Incidencia / No pedido. Lo define BMG. |
| **Privac.** | Público (lo ve el cliente) o Privado. |
| **Seguimiento** | Área responsable (TALLER, CLIENTE, LOGISTICA…). |
| **Cambio** | Manual o Automático. |
| **Siguientes** | A qué estados se puede pasar desde este. |
| **Mail / Tiempo / Gatillo** | Aviso por mail, días de permanencia y si inicia o detiene el tiempo de producción/validación. |

> **Ojo con los nombres.** En varios estados el nombre genérico y el nuestro no tienen nada que ver, porque se reaprovecharon IDs. Por ejemplo, el 24 genérico es "REIMPRESIÓN INTERNA" pero para nosotros es "Encuadernado finalizado", y el 51 genérico es "EN ALZADO" pero para nosotros es "Guillotinado inicial terminado". **Siempre guiarse por el ID y por el nombre en filial**, nunca por el genérico.

### ¿La API respeta "Siguientes"?

**No parece.** El 2026-12-14 se pasó `PED00702070` línea 1 de 61 a 99 por API cuando el 61 no tenía ningún siguiente configurado, y BMG lo aceptó. V2.0 también manda 59, 61, 49, etc. sin que BMG lo rechace. "Siguientes" parece limitar solo los cambios **manuales** desde la web de BMG. Igual se mantiene alineado con el flujo real para que la gente no pueda mover un pedido a un estado que no corresponde.

---

## 2. Flujo antes de producción

```
  1 Presupuesto pendiente
          ▼
  2 Presupuesto enviado ──► 3 Rechazado
          │            └──► 44 Vencido ──► (vuelve a 2, o 3, o 38)
          ▼
  4 Pendiente de original ◄─────────────────────────┐
          │                                         │
          ▼  (cómo llegan los archivos)             │
  5 Web · 6 Medios físicos · 7 E-mail · 8 FTP       │
          │                                         │
          │  desde 5 también:                       │
          │   46 Anticipo pendiente → 47 Recibido   │
          ▼                                         │
  9 En validación ──► 34 Incidencia → 35 Respondida ┤ (vuelve a 5, 9 o 16)
          │      └──► 41 Consulta a comercial → 42  │
          │                                         │
          ├──► 10 Muestra digital ──► 14 Aprobada   │
          │                      └──► 15 Rechazada ─┘
          ▼                             │
  16 Imposición pendiente ◄─────────────┘
          ▼
  (17 Primera impresión, opcional)
          ▼
  19 Producción coordinada  →  flujo de producción

  18 Reimpresión pendiente ──► 19 Producción coordinada
                          └──► directo al paralelo (59, 60, 61, 63, 49)

  Desde 2, 4 y 9 se puede ir a 38 Anulado.
  Todos ↔ 99 Incidencia interna.
```

- **No hay muestras físicas** de libros: el cliente que quiere una prueba hace un pedido de 1 ejemplar. La única muestra que se usa es la **digital (10)**.

## 3. Flujo de producción

```
  19 Producción coordinada
          ▼
 ┌──────── PARALELO: se pasa libremente entre estos ───────┐
 │  INTERIOR B/N         INTERIOR COLOR        TAPA        │
 │  59 En impresión*     60 En impresión*      49 Impresa  │
 │        ▼                    ▼                 ▼        │
 │  61 Impreso           63 Impreso            21 Laminada │
 └─────────────────────────┬───────────────────────────────┘
                           ▼  (cuando se terminó de juntar)
  22 Pendiente de guillotinado inicial
          ▼
  51 Guillotinado inicial terminado
          ▼
  23 Encuadernando*
          ▼
  24 Encuadernado finalizado
          ▼
  26 Realizado Guillotinado Final*
          ▼
  52 En Embalaje
          ▼
  25 Producido
          ▼
  Logística: 27 En proceso de envío → 32 Enviado → 43 Entregado

  * = estado de inicio de una actividad: es OPCIONAL (a veces se marca el
      inicio y a veces no), así que se puede saltear.
  Todos ↔ 99 Incidencia interna.
```

- **El paralelo:** un libro puede tener interior B/N, interior color o los dos, y siempre tapa. Cada rama avanza por su lado y BMG muestra **el último estado que se mandó**, venga de la rama que venga. Por eso dentro del paralelo se puede pasar de cualquier estado a cualquier otro (por ejemplo, de "Interior ByN Impreso" a "Tapa Impresa").
- **Salida del paralelo:** solo desde un estado de rama terminada (61, 63 o 21) hacia el 22, cuando se juntaron tapa e interior.
- **Facturado (53) no se usa.**

## 4. Qué estado manda V2.0 en cada operación de la OF

Definido en `common/bmg_estados_mapeo.py` (`MAPEO_ESTADOS_BMG`). V2.0 usa **el ID**; el nombre de `BMG_STATUS_MAP` es solo una etiqueta.

| Operación en Odoo | Al empezar | Al terminar |
|---|---|---|
| Imprimir Interior (B/N) | 59 En Impresión Interior ByN | 61 Interior ByN Impreso |
| Imprimir Interior Color | 60 En Impresión Interior Color | 63 Interior Color Impreso |
| Imprimir Tapa | — | 49 Tapa Impresa |
| Laminar | — | 21 Tapa Laminada |
| Juntar Tapas e Interior | — | 22 Pendiente de guillotinado inicial |
| Guillotinar Tapa e Interior | — | 51 Guillotinado inicial terminado |
| Encuadernar | 23 Encuadernando | 24 Encuadernado finalizado |
| Guillotinado Final | 26 Realizado Guillotinado Final | 52 En Embalaje |
| Empacar | — | 25 Producido |

Antes de producción, `common/bmg_task_sync.py` (`aplicar_accion_por_estado_bmg`) reacciona a lo que cambia en BMG: 5 → manda 9; 14 → manda 16; 15 → manda 4; 38 → cancela el pedido en Odoo. `ESTADOS_NO_CONFIRMABLES_PARA_OF` (en `common/mapeos.py`) lista los estados en los que **no** se crea la OF (incluye 99, incidencias y consultas).

## 5. Estados que quedaron sin uso

Siguen asignados a la filial (no se borraron), pero ya no forman parte del flujo: ningún estado del flujo los tiene como siguiente, salvo el 99, que puede ir a cualquiera.

| ID | Nombre en filial | Por qué |
|---|---|---|
| 11 | Muestra a producir | No se hacen muestras físicas |
| 12 | Muestra producida | Ídem |
| 13 | Muestra enviada | Ídem |
| 20 | Tapa Guillotinada | Era de las OF anteriores al 2026-08-21 (la tapa se guillotinaba sola). Hoy se guillotina tapa e interior juntos (51) |
| 48 | Tapa provista pendiente | No se usa |
| 53 | Facturado | No se usa |

`MAPEO_ESTADOS_BMG` todavía tiene `GUILLOTINAR_TAPA` (20) y `GUILLOTINAR_INTERIOR` (51) para OF viejas con la estructura anterior.

## 6. Cómo editar a futuro

### Cambiar el nombre de un estado
1. Abrir **Configurar** del estado.
2. Cambiar **"Nombre del estado en la filial"** y **Aceptar**.
3. Actualizar la etiqueta en `common/bmg_estados_mapeo.py` (`BMG_STATUS_MAP`) y en este documento. El código usa el ID, así que renombrar no rompe nada, **salvo** los estados que se buscan por nombre con `get_bmg_status_id("...")`: ANULADO, ARCHIVOS RECIBIDOS WEB, EN VALIDACIÓN, IMPOSICIÓN PENDIENTE, MUESTRA APROBADA, MUESTRA RECHAZADA, PENDIENTE DE ORIGINAL, PRESUPUESTO ENVIADO. Si se renombra uno de esos en BMG, cambiar **también** la clave en `BMG_STATUS_MAP` o el código deja de reconocerlo.

### Cambiar los "Siguientes"
- **A mano:** en Configurar, sección **Lógica de estados → Estados siguientes**, tildar/destildar y **Aceptar**. Para un par de estados alcanza.
- **Muchos estados a la vez** (como se hizo el 2026-12-14): con la sesión de BMG abierta en el navegador, en la página de la tabla, correr en la consola un script que abre cada "Configurar" en un iframe oculto, deja tildadas **exactamente** las casillas `status_siguientes` de la lista y aprieta "Aceptar":

  ```js
  const plan = { 22: [51, 99], 23: [24, 99] /* ID: [siguientes] */ };
  const fr = document.createElement('iframe'); fr.style.display = 'none'; document.body.appendChild(fr);
  const cargar = url => new Promise(r => { fr.onload = () => r(); fr.src = url; });
  for (const [id, lista] of Object.entries(plan)) {
    await cargar('/status_filial.cfm?paso=3&filial=128&status_pedido=' + id);
    const d = fr.contentDocument;
    const cbs = [...d.querySelectorAll('input[name=status_siguientes]')];
    cbs.forEach(c => c.checked = lista.map(String).includes(c.value));
    const ok = new Promise(r => { fr.onload = () => r(); });
    [...d.querySelectorAll('input')].find(e => e.value === 'Aceptar').click();
    await ok;
  }
  ```
  Después, **recargar la tabla y comparar** la columna "Siguientes" con lo planeado.
- Otros campos del formulario: `status_cambio` (`M` manual / `A` automático), `status_dias_permanencia` (plazo en días), `status_publico` (1 público / 0 privado).

### Cambiar el estado de un pedido por API
Método SOAP `BMBillingStatusChange` (WSDL en `mapeos.WSDL_URL`), con las credenciales de `common/mapeos.py` (no escribirlas a mano):

```python
from common import mapeos
from zeep import Client
c = Client(mapeos.WSDL_URL)
c.service.BMBillingStatusChange(OrderCode='PED00702070', OrderLine=1, StatusId=99,
    FacilityUserId=mapeos.FACILITY_USER_ID, Password=mapeos.PASSWORD,
    Comments='texto que ve el cliente/BMG')
```
- `Comments` queda en `LineStatusComment` (el comentario normal). La API **no** permite escribir el comentario interno.
- Verificar después con `BMBillingByOrder(OrderCode=...)`: `LineStatusId`, `LineStatus`, `LineStatusComment`.
- Si V2.0 sigue el pedido, en su próxima vuelta script_02 detecta el "CAMBIO DE ESTADO" y corre `aplicar_accion_por_estado_bmg` para el estado nuevo.

---

## 7. Configuración de "Siguientes" al 2026-12-14

| ID | Nombre en filial | Siguientes |
|---|---|---|
| 5 | Archivos recibidos web | 4, 9, 46, 99 |
| 9 | En validación | 10, 16, 34, 38, 41, 99 |
| 18 | Reimpresión pendiente | 19, 49, 59, 60, 61, 63, 99 |
| 19 | Producción coordinada | 49, 59, 60, 61, 63, 99 |
| 59 | En Impresión Interior ByN | 21, 49, 60, 61, 63, 99 |
| 60 | En Impresión Interior Color | 21, 49, 59, 61, 63, 99 |
| 61 | Interior ByN Impreso | 21, 22, 49, 59, 60, 63, 99 |
| 63 | Interior Color Impreso | 21, 22, 49, 59, 60, 61, 99 |
| 49 | Tapa Impresa | 21, 59, 60, 61, 63, 99 |
| 21 | Tapa Laminada | 22, 59, 60, 61, 63, 99 |
| 22 | Pendiente de guillotinado inicial | 51, 99 |
| 51 | Guillotinado inicial terminado | 23, 24, 99 |
| 23 | Encuadernando | 24, 99 |
| 24 | Encuadernado finalizado | 26, 52, 99 (cambio manual, sin plazo) |
| 26 | Realizado Guillotinado Final | 52, 99 |
| 52 | En Embalaje | 25, 99 |
| 25 | Producido | 27, 32, 34, 43, 99 |
| 99 | Incidencia interna | 1 a 49, 51, 52, 59, 60, 61, 63 |

Los demás estados (1–4, 6–8, 10, 14–17, 27–47) no se tocaron: ver la tabla en BMG.

## Registro de cambios

### 2026-12-14
- **Nombres:**
  - 22: "Pendiente de Encuadernar" → **"Pendiente de guillotinado inicial"**, porque después de juntar va el guillotinado de tapa e interior, no la encuadernación.
  - 51: "Interior Guillotinado" → **"Guillotinado inicial terminado"**.
- **Siguientes** rehechos según el flujo real (sección 7). Antes:
  - el 19 solo iba al 51;
  - 59, 60, 61 y 63 no tenían siguientes;
  - el 24 iba a 16 y 19, heredado de "Reimpresión interna".
- **Quitados:**
  - 11 y 13 de los siguientes del 9 (no hay muestras físicas);
  - 48 de los del 5 y del 18;
  - 9, 17 y 18 de los del 49;
  - 46 y 16 de los del 18.
- **24:** cambio Automático → **Manual** y plazo de 1 día → **0**.
- **99:** se agregaron 51, 52, 59, 60, 61 y 63 como siguientes, para poder volver de una incidencia interna a esos estados.
- `BMG_STATUS_MAP` en `common/bmg_estados_mapeo.py`: etiquetas del 22 y del 51 actualizadas a los nombres nuevos (solo texto; el código usa el ID).
