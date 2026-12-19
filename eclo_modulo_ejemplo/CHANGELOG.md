# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versiones `<serie>.MAYOR.MENOR.PARCHE`.

## [19.0.1.0.0]

### Agregado

- Registro de ejemplo con responsable y compañía, botón Confirmar, vistas de lista, formulario y búsqueda.
- Permisos en `security/ir.model.access.csv` y reglas en `security/eclo_ejemplo_security.xml`: el usuario
  interno crea, lee y modifica sus propios registros; el administrador, todos; nadie ve registros de
  compañías que no tiene activas.
- Pruebas del flujo principal y de los permisos.
