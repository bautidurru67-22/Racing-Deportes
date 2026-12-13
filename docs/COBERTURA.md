# Racing Deportes | Corte del 13 de diciembre de 2026

Carga en el proyecto compartido, con tablas rd_ independientes del catálogo IDA. El paquete fuente permanece privado. No volver a ejecutar la primera migración en la base ya inicializada.

## Datos

La consulta a rd_coverage devuelve 83 registros de competencias o secciones, 7.004 eventos, 702 con Racing Club y 1.567 filas de posiciones. Hay 470 eventos sin fecha y 12 secciones sin eventos. No existe un denominador oficial completo. Las 385 inscripciones corresponden a 345 identificadores provisionales por nombre. No usar esos identificadores como prueba de identidad. Las imágenes se indexaron por hash y quedan fuera del acceso público.

Se conservan los registros 2025 en el paquete fuente. Los 327 partidos con fecha en 2027 pertenecen a ediciones iniciadas en 2026. El motor no descubre automáticamente nuevas competencias.

## Operación

El workflow corre a las 09 UTC. La primera ejecución leyó 3.670 resultados LPF de juveniles. Los proveedores restantes requieren extracción o validación adicional. El marcador de una consulta vacía no se considera cero. No se actualizan resultados finales en forma automática. La auditoría de las 16 posiciones de futsal femenino se hizo por separado y quedó registrada en rd_changelog.

El frontend web es la base técnica de Claude. La versión institucional v5.0 se conserva por separado. Las vistas de plantel y estadísticas requieren permisos independientes. No exponer la clave administrativa al navegador ni incorporar a GitHub el paquete privado.
