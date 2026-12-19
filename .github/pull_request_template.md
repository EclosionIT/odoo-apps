## Qué cambia y por qué

<!-- Título del PR en Conventional Commits: tipo(modulo): descripción, en español. -->

## Lista de chequeo

- [ ] Pruebas: cada corrección lleva una prueba que fallaba antes; corrí las pruebas del módulo tocado y de
      los que dependen de él (pegue el resultado o el enlace al CI).
- [ ] Versión: subí `version` en el `__manifest__.py` de cada módulo tocado (`<serie>.x.y.z`) y agregué la
      entrada en su `CHANGELOG.md`. Cambios en valores liquidados o contables van en **Cambiado** con el
      antes y el después.
- [ ] Migración: si cambia la estructura o los datos existentes, hay script en `migrations/<versión>/`
      (idempotente) o explico por qué no hace falta.
- [ ] Vistas: si cambia una vista, adjunto capturas de antes y después.
- [ ] Sin datos de clientes (nombres, NIT, cuentas, credenciales, URLs) ni secretos.
- [ ] Permisos: los modelos nuevos tienen su acceso (`security/ir.access.csv` en 20.0;
      `security/ir.model.access.csv` y reglas `ir.rule` en 19.0).
- [ ] Si el cambio vale para la otra serie: PR aparte con `git cherry-pick -x` hacia esa rama.

## Cómo probarlo

<!-- Base, módulos a instalar y pasos para verificar el cambio. -->
