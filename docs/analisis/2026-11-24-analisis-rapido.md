# Análisis rápido — youtube-revenue-simulator (24-nov-2026)

Diagnóstico, sin cambios al código. Pedido de Giovanni.

## 1. Contexto recuperado

- Graphiti (`youtube-revenue-simulator`, `neckr0ik-global`): el repo es público, de portafolio, y ya está descrito con las mismas reglas del README (RPM = CPM × 0.55, YPP 1,000 subs + 4,000 h, membresías ≥ 30,000 subs como decisión de modelado). La memoria global anota que Digital Forge usa el código de gráficos de este repo como fuente (25-oct-2026).
- Qdrant: nada específico del repo. Hay contexto de Impulse Labs (stack de IA recomendado, guía de marca, auditoría del sitio) útil para el punto 4.

## 2. Revisión con Nemotron: no se pudo

La herramienta `opencode_run` responde `online` en `opencode_status`, pero toda ejecución falla con `Unrecognized flag: --dir in command opencode run` (dos intentos, con y sin modelo explícito). Es un error del envoltorio, no del código enviado. **No hay hallazgos de Nemotron que contrastar**, así que no se puede decir qué acertó. La revisión de abajo es mía.

## 3. Verificación

- `pip install -r requirements.txt` y `pytest -q`: **31 passed** (4.4 s).
- `python main.py --no-charts` reproduce el README al centavo (YPP mes 20, 10K subs mes 35, $29,727.28 total, $2,527.27 en anuncios, pico $1,871.39; tabla de nichos igual).
- **Reglas de YPP (Firecrawl, páginas oficiales de YouTube Help, consultadas hoy):**
  - Vigentes hoy: 1,000 subs + 4,000 horas públicas en 12 meses (o 10 M de vistas de Shorts en 90 días). El nivel inferior (500 subs + 3 subidas + 3,000 h o 3 M de vistas de Shorts) también está en la página oficial de cambios.
  - **Cambio próximo:** desde el **1-feb-2027** los canales nuevos necesitarán **8,000 horas en 365 días** (o 20 M de vistas de Shorts en 90 días) además de 1,000 subs. Los canales que ya están en YPP no se ven afectados. Fuente: https://support.google.com/youtube/answer/12843009
  - Además: la revisión de la solicitud tarda "típicamente cerca de 1 mes" y YouTube puede quitar la monetización a canales inactivos.

## 4. Hallazgos del código

| # | Hallazgo | Gravedad | Verificado |
|---|---|---|---|
| 1 | `MONETIZATION_MIN_WATCH_HOURS = 4_000` quedará desactualizado el 1-feb-2027 (8,000 h). Con 8,000 h el mes de monetización del escenario por defecto se retrasa (hoy mes 20) y cambia casi toda la tabla de sensibilidad. | Alta (fecha conocida) | Sí, contra fuente oficial |
| 2 | Las membresías no exigen YPP en `simulate()` (ads y patrocinios sí). Con `memberships_min_subs=0` y `memberships_start_month=1` hay ingreso por membresías en 19 de 19 meses previos a YPP. Con los valores por defecto no se ve porque el umbral de 30,000 subs lo oculta. | Media | Sí, ejecutado |
| 3 | Un `niche` mal escrito en `MY_CHANNEL` usa el CPM por defecto (8.0) en silencio. El CLI lo evita con `choices`, el dataclass no. | Baja | Sí, ejecutado |
| 4 | `main.py` imprime "Outputs saved to output/" aunque se use `--no-charts` sin `--csv`. | Cosmética | Sí, salida de arriba |
| 5 | El modelo supone que los patrocinios requieren YPP. En la práctica un patrocinador no la exige; el supuesto retrasa ese ingreso y es el que hace que el nicho cambie el total solo ~8 %. Ya está documentado como supuesto en el README, pero conviene decirlo como tal. | Supuesto | Razonamiento, no medido |
| 6 | Sensibilidad: con `sponsorship_fee_usd=0` el total a 36 meses es $2,527 (Finanzas) contra $402 (Gaming), o sea ~6× entre nichos. El "~8 %" del README depende por completo del patrocinio plano de $800 × 2. | Informativo | Sí, ejecutado |
| 7 | Sin retraso de revisión (~1 mes) entre cumplir el umbral y monetizar, ni modelo de inactividad. | Baja | Fuente oficial |

Lo que está bien: validación de flags, las limitaciones del README son honestas, CI y tests offline, y la salida de muestra es reproducible.

## 5. ¿Sirve para la línea de video de Impulse Labs (Higgsfield, Digital Forge)?

Opinión breve: **sirve como pieza de demostración, no como producto.** Es un escenario con supuestos editables, sin datos reales de YouTube; el propio README dice que no es un pronóstico. Dos usos razonables, con riesgo bajo:

1. **Gancho de contenido:** convertir el gráfico de comparación de nichos en un explainer corto producido con Higgsfield y mostrarlo en Digital Forge como ejemplo de "datos → video".
2. **Calculadora de entrada** para clientes creadores, siempre rotulada como escenario ilustrativo.

Antes de promocionarlo conviene actualizar el umbral de 8,000 h (hallazgo 1) y calibrar CPMs con datos reales de LATAM; hoy los CPMs son de rango medio ilustrativo y los de LATAM suelen ser mucho menores. Si Impulse Labs lo presenta como herramienta de estimación de ingresos, ese es el punto donde habría riesgo de expectativas; mientras se etiquete como simulador de escenarios, es defendible.

## 6. Conectores (sin activar)

- **YouTube (transcripciones/info de video):** `youtube_transcript` y `video_info` del conector de transcripción, para calibrar retención y duración con canales reales de un nicho. No vi un conector llamado "tubealfred" en esta sesión; no puedo confirmar qué skills trae.
- **Higgsfield:** un explainer de 30–60 s del gráfico por nicho, y `virality_predictor` para probar el hook antes de publicar. Cuesta créditos; cotizar primero con `estimate_video_cost`.
- **Vercel / Replit (demo):** el repo es una CLI; una demo web exigiría un envoltorio. La opción barata es publicar en Vercel los PNG y la tabla como página estática. Replit solo si se quiere sliders interactivos.

## 7. Siguientes pasos sugeridos (a decisión de Giovanni)

1. Parametrizar el umbral de horas y fechar la regla (4,000 h hasta 31-ene-2027, 8,000 h desde el 1-feb-2027); actualizar README y tests en el mismo cambio.
2. Exigir YPP a las membresías o documentar que no lo exige.
3. Validar `niche` en `ChannelConfig`.
