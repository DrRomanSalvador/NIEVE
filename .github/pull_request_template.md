## Qué cambia
Describe el cambio completo y los archivos afectados.

## Por qué
Explica el problema que resuelve y el comportamiento esperado.

## Cómo se probó
Incluye comandos, CI y resultados asociados al SHA exacto de cabeza.

## Riesgos
Enumera riesgos residuales y condiciones de rollback.

## Qué NO cubre
Declara explícitamente los límites de esta PR.

## Checklist B2 obligatorio
- [ ] Diff completo revisado; archivos y efectos secundarios inventariados.
- [ ] Auditoría W4.2 adjunta: todas las llamadas a \`_initialize_locked\`, DDL/DML de inicialización y cargas de \`database/init.sql\`, con archivo y línea.
- [ ] \`w42-audit\` pasa sobre el SHA exacto de cabeza.
- [ ] CI completo pasa sobre el SHA exacto de cabeza.
- [ ] No se han ejecutado escrituras de prueba ni migraciones en producción.
