# generador_cortes_papel

Genera en Odoo los "productos hijos" (pliegos de papel cortados a una medida
menor) y sus Listas de Materiales (LdM) de corte, a partir de un papel padre
(pliego grande de materia prima), calculando de antemano qué cortes óptimos
salen de ese pliego.

> Nota: una versión anterior de este README decía que estos scripts "no se
> usan activamente" y nombraba un `generador_hijos_papel.py` que ya no
> existe. Quedó desactualizado tras la reescritura en la familia
> `gestor_*.py` descripta abajo — este documento refleja el código actual.

## La familia `gestor_*.py`

`gestor_obra.py`, `gestor_coteado.py`, `gestor_ahuesado.py` y
`gestor_fabricacion_odoo.py` son **el mismo código, copiado 4 veces** — la
única diferencia entre ellos es el nombre del CSV de input que cada uno lee
en `main()` (hardcodeado):

| Script | CSV que lee |
|---|---|
| `gestor_obra.py` | `materia_prima_obra.csv` |
| `gestor_coteado.py` | `materia_prima_coteado.csv` |
| `gestor_ahuesado.py` | `materia_prima_ahuesado.csv` |
| `gestor_fabricacion_odoo.py` | `materia_prima.csv` |
| `gestor_general.py` | el que le pases con `--input_csv` (único parametrizable) |

**Ojo:** al ser copias, cualquier fix de lógica hecho en uno hay que
replicarlo a mano en los otros 4 (o mejor, migrar todo a usar
`gestor_general.py --input_csv ...`, que es funcionalmente idéntico pero
sin el CSV hardcodeado).

## Flujo general (dentro de `main()`)

1. Lee el CSV de input fila por fila. Sólo se procesan las filas cuya
   categoría sea `__export__.product_category_materia_prima_papel`.
2. De la columna **Nombre** extrae el gramaje (`\d+gr`) y la medida
   (`\d+x\d+cm`) con `get_paper_info()`. Si el nombre no matchea ese patrón,
   la fila se ignora en silencio.
3. Asegura que el producto **padre** (el pliego grande) exista en Odoo
   (`ensure_product_exists`): busca por el `ID` externo de la fila del CSV y
   lo crea si falta.
4. Calcula (o reusa de caché) los cortes óptimos posibles para ese tamaño de
   pliego:
   - Busca en `cortes_optimos.db` (tabla `analisis`) un análisis ya hecho
     para ese pliego, con mínimo 21x30cm, máximo = tamaño del pliego,
     incremento 0.1cm.
   - Si no existe, ejecuta `optimizador_cortes.py` como subproceso, que
     calcula todos los cortes posibles y los guarda en `cortes_optimos.db`
     (tablas `analisis` + `resultados`), generando además un PDF de layout
     por corte en `layouts_pdf/` (nombre `Corte_{pliego_w}x{pliego_h}_{corte_w}x{corte_h}.pdf`,
     medidas en mm).
5. Por cada corte óptimo encontrado, crea (si no existe ya) el producto
   **hijo** en Odoo + su LdM de corte (componente = producto padre, operación
   en el centro de trabajo "Guillotina Principal Polar Mohr", con el PDF de
   layout adjunto como hoja de trabajo).
6. Registra en `gestion_fabricacion.db` (tablas `papeles_padre` /
   `hijos_generados`) qué combinaciones padre+corte ya se generaron, para no
   reprocesarlas en la próxima corrida (salvo `--forzar-regeneracion`).

## Modos de ejecución (flags)

- **(sin flags)** — modo individual vía API: por cada corte nuevo, crea
  producto + LdM uno por uno (`create_child_product_and_bom`).
  ⚠️ **Tiene un bug real:** antes de crear la LdM sólo chequea
  `bom_model.search([('product_tmpl_id', '=', child_template_id)])` — es
  decir, "¿ya existe *alguna* LdM para este hijo?", sin importar de qué
  papel padre viene. Si el mismo corte (ej. 15x21cm) se puede sacar tanto de
  un pliego de 72x102 como de uno de 65x95, sólo queda registrada la LdM del
  **primer** padre que se procesó — Odoo nunca ofrece la alternativa del
  segundo pliego aunque haya stock. Evitar este modo si hay papeles
  distintos que puedan generar el mismo corte.
- **`--procesar-lotes`** — agrupa todos los cortes de cada papel padre y los
  crea en Odoo en batch (`procesar_lotes_en_odoo`). Este modo **no tiene el
  bug anterior**: el ID externo de cada LdM incluye el nombre completo del
  papel padre (`mrp_bom_creacion_de_pliego_{corte}_desde_{padre}`), así que
  sí se crean LdMs alternativas por cada padre posible para un mismo corte.
  Además es mucho más rápido (menos llamadas a la API). **Es el modo
  recomendado**, sobre todo para correr en segundo plano / desatendido.
- **`--csv`** — en vez de pegarle a la API de Odoo, escribe un CSV por papel
  padre en `csv_productos_hijos/` listo para importar manualmente en Odoo.
  No consulta ni actualiza `gestion_fabricacion.db`.
- **`--forzar-regeneracion`** — ignora `gestion_fabricacion.db` y reprocesa
  todos los cortes aunque ya estén marcados como generados.
- **`--adjuntar-pdfs`** / **`--forzar-adjuntar-pdfs`** — modo aparte, no
  genera nada nuevo: busca LdMs de corte ya existentes en Odoo (por
  `ir.model.data` con prefijo `mrp_bom_creacion_de_pliego`) a las que les
  falte el PDF de hoja de trabajo, y se lo adjunta leyéndolo de
  `layouts_pdf/`. Con `--forzar-...` lo reescribe aunque ya tengan uno.

## Otro bug conocido (afecta a todos los modos)

**Papeles padre creados sin costo:** `ensure_product_exists` sólo setea
`name`, `type`, `categ_id`, `purchase_ok`, `sale_ok` al crear un papel padre
que no existía en Odoo — ignora por completo las columnas de
Proveedor/Divisa/Precio del CSV. Si el script crea el padre automáticamente,
queda con costo $0 en Odoo.
*Mitigación manual:* importar el CSV de materia prima directamente desde la
interfaz de Odoo (que sí respeta esas columnas) antes de correr el script, en
vez de dejar que `ensure_product_exists` lo cree.

## Cómo generar los hijos de UN solo papel puntual

El script no acepta filtrar por nombre/gramaje/medida por línea de comandos
— procesa TODO lo que esté en el CSV de input. Para generar sólo, por
ejemplo, los hijos de "Papel Obra 90gr. 72x102cm":

1. Armar un CSV con una única fila para ese papel (misma estructura de
   columnas; se puede copiar la fila exacta desde `materia_prima.bak.csv`,
   que trae el listado completo de papeles "Obra" con sus distintos
   gramajes/medidas).
2. Correrlo con `gestor_general.py --input_csv <ese_csv> --procesar-lotes`
   (no hace falta tocar `materia_prima_obra.csv`, que es el que usa
   `gestor_obra.py` por defecto).

## Archivos de datos

- `materia_prima_obra.csv` / `materia_prima_coteado.csv` /
  `materia_prima_ahuesado.csv` / `materia_prima.csv` — inputs que cada
  script hardcodeado lee (se editan a mano antes de correr).
- `materia_prima.bak.csv` — listado de referencia con todos los papeles
  conocidos (Obra en distintos gramajes/medidas, etc.), útil para copiar de
  ahí la fila que se necesite.
- `cortes_optimos.db` — caché de resultados del optimizador de cortes
  (independiente de Odoo, no se borra entre corridas).
- `gestion_fabricacion.db` — registro de qué productos hijos/LdMs ya se
  generaron en Odoo, para no duplicar trabajo entre corridas.
- `layouts_pdf/` — PDFs de layout de corte generados por
  `optimizador_cortes.py`, adjuntados como hoja de trabajo de cada LdM.
- `csv_productos_hijos/` — output del modo `--csv`.

## Conexión a Odoo

Usa las credenciales de `common/mapeos.py` (`ODOO_URL`, `ODOO_DB`,
`ODOO_USUARIO`, `ODOO_CONTRASENA`) — es la misma Odoo de **producción** que
usan los scripts `script_0X_*.py` de la raíz del proyecto. Correr cualquiera
de estos `gestor_*.py` crea productos y LdMs reales en esa Odoo; no hay
ambiente de prueba separado.

## Uso del optimizador en forma independiente

Si sólo hace falta recalcular/consultar un layout de corte, sin tocar Odoo:

```bash
# Listar los análisis ya guardados en caché
python optimizador_cortes.py --listar-analisis

# Forzar el cálculo de un corte específico para un pliego
python optimizador_cortes.py --pliego 72x102 --agregar-corte 15x21
```

Genera (o reusa) el PDF esquemático correspondiente en `layouts_pdf/`.
