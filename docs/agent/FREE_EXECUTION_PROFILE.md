# Perfil de ejecucion gratuita

Estado: propuesta implementada en una rama; requiere CI y revision antes de integrarse.

## Objetivo y limite

Este perfil elimina dependencias de facturacion de la automatizacion del repositorio. No intenta ofrecer un agente LLM gratuito: no existe una garantia de uso ilimitado y gratuito de modelos externos. Las decisiones automaticas se limitan a comprobaciones deterministas y reproducibles; la ingenieria que requiera razonamiento o cambios de codigo sigue siendo una tarea revisada mediante pull request.

## Componentes permitidos

- GitHub Actions en runners estandar para este repositorio publico, con permisos minimos y sin entornos de despliegue.
- Python de biblioteca estandar para auditorias locales y validaciones.
- Fuentes publicas sin credenciales solo para consultas de lectura, sujetas a disponibilidad y limites de cada proveedor.
- Artefactos de CI solo cuando aporten evidencia necesaria; no se generan en el workflow de politica de coste.

## Componentes desactivados por defecto

- Anthropic/Claude API, OpenAI API u otro proveedor LLM facturado por token.
- Railway CLI, Railway Agent, despliegues, reinicios, cambios de variables, recursos o configuracion.
- Bases de datos gestionadas, almacenamiento, servicios de mapas, tiles o APIs con facturacion por uso.
- Secretos, credenciales de despliegue, environments protegidos y permisos de escritura del token GitHub.
- Workflows programados que generen ejecuciones recurrentes sin una necesidad demostrada.

## Reglas de ejecucion

1. El workflow de este perfil se ejecuta por push, pull request o solicitud manual; no tiene cron.
2. Usa un runner estandar de GitHub, contents: read, un unico checkout y un timeout corto.
3. No lee secretos, no solicita permisos de escritura, no despliega y no llama a Railway.
4. El control de coste falla cerrado si se introduce una credencial, un entorno, un paso de despliegue o una accion externa no aprobada.
5. El CI automatizado no consulta endpoints de produccion Railway: incluso un GET puede despertar un servicio medido por uso.
6. La automatizacion no puede fusionar PR, modificar protecciones, ejecutar SQL de produccion ni alterar servicios.
7. Las pruebas de integracion usan servicios efimeros dentro del runner. No deben apuntar a bases de datos reales.
8. Los conectores de datos publicos solo se activan en workflows separados, con cuotas/limites documentados y sin credenciales pagadas.

## Garantia que si se puede afirmar

El workflow free-execution-policy no contiene integraciones facturables ni acciones de despliegue y usa permisos de solo lectura. El coste monetario del runner estandar para un repositorio publico depende de las condiciones vigentes de GitHub; la gratuidad de servicios externos y su disponibilidad no se presume.

## Fuera de alcance

Este perfil no convierte Railway en hosting gratuito, no mantiene un backend despierto, no garantiza ejecucion 24/7, no proporciona un LLM gratuito y no demuestra que todos los conectores de datos externos sean ilimitados. No se debe integrar PR #36 ni desplegar un worker persistente en Railway como parte de este perfil: su consumo debe evaluarse por separado.
