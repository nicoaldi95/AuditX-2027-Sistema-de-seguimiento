# AuditX 2027 · Sistema de seguimiento

Aplicación independiente de [MenuPrueba](https://github.com/nicoaldi95/MenuPrueba). Angular 21, TypeScript y Chart.js en el navegador. Flask sirve el frontend compilado y la API en el mismo origen. SQLAlchemy y Alembic mantienen el proyecto en SQLite o PostgreSQL. Flask-Login gestiona el acceso mediante sesiones.

## Instalar en local

Requisitos probados con Python 3.12, Node 24 y npm 11. Desde la raíz del repositorio, crea y activa un entorno virtual.

```sh
python -m venv .venv
source .venv/bin/activate
```

En PowerShell usa `.\.venv\Scripts\Activate.ps1` para la activación. Luego ejecuta estos comandos desde la raíz.

```sh
python -m pip install -r requirements.txt
python -c "import secrets,pathlib; pathlib.Path('.env').open('x').write('SECRET_KEY='+secrets.token_hex(32))"
npm --prefix frontend ci
npm --prefix frontend run build
python -m flask db upgrade
python -m flask seed
python -m flask admin alex
python -m flask run
```

El comando admin solicita una contraseña de 12 caracteres como mínimo. No hay contraseñas iniciales. Abre [el tablero local](http://127.0.0.1:5000). Para volver a iniciar basta el último comando. Repite el build cuando cambies el frontend. El compilador Angular usa AOT y enlaza las bibliotecas antes del empaquetado con esbuild.

## Operación

1. En **Administración → Usuarios** crea la cuenta del cliente con Administrador desmarcado y Activo marcado. Puedes desactivar cuentas o cambiar contraseñas. Los cambios invalidan las sesiones de esa cuenta. Para recuperar acceso crea otro administrador desde la consola privada.
2. Abre **Administración → Editar proyecto**. Confirma inicio, fin, alcance, último cambio, próximo paso y elementos actuales. La fase y el paquete destacados se eligen por separado. Fija fechas reales y previstas en los registros del cronograma. Las fechas exactas se dejan vacías hasta confirmación. Los hitos iniciales son previsiones.
3. En **Fases** y **Paquetes** registra estimación, horas ejecutadas y responsable. Para borrar un registro reasigna primero sus dependencias e hijos. Cada dependencia apunta a un registro del mismo tipo. En Actividades selecciona el paquete, filtra por estado o busca por responsable. Arrastra una tarjeta entre columnas y confirma el cambio en el editor. También puedes usar Editar en la tabla con teclado.
4. En cada actividad registra el nivel de validación, el estado y los enlaces HTTPS al commit y la evidencia. Los campos del tablero, incluidas observaciones y enlaces de actividades, son visibles al cliente. Para comentarios confidenciales usa una entrada privada en Bitácora. La casilla de publicación controla exclusivamente la entrada. El historial registra autor, fecha, motivo y avance anterior y nuevo. Los eventos de cuentas se reservan a administradores.
5. Usa la flecha de actualización para consultar los cambios de otros usuarios. Si otra sesión guardó antes, recarga y aplica los cambios de nuevo. Los informes combinan la situación actual y las entradas de bitácora del período UTC elegido. El cliente solo recibe entradas públicas. No compartas una descarga interna sin revisarla.
6. La pestaña GitHub consulta bajo demanda la primera página de commits, solicitudes y asuntos de MenuPrueba. No cambia el avance. El token opcional permanece en el servidor. Usa solo lectura para ese repositorio y recuerda que la información consultada se muestra también al cliente.

## Interpretación del avance

El corte del 27 de diciembre de 2026 reutiliza el tablero inicial y el menú hasta BA-09. Los 117 registros de cuatro paquetes incluyen dos enlaces. Los paquetes sin inventario aún no tienen evidencia de avance automático. La cobertura excluye enlaces y cuenta configurados o superiores. En Planificación hay 13 de 70, aproximadamente 19 %. No hay pruebas de aprobación en esa fuente.

El indicador global inicial es 37,9 % redondeado a 38 %. Se pondera por las 1.960 horas del desglose semanal, distinto de las 1.920 del acta. Diseño e Implementación usan estimaciones manuales de 35 % y 30 %. Confirma las cifras antes de compartir. La carga inicial no sobrescribe un proyecto existente.

- Un porcentaje manual, incluido 0, prevalece sobre el cálculo. Vacía ese campo para activar el cálculo automático. Se exige una justificación en cada guardado.
- La escala inicial de evidencia es una decisión de implementación editable en domain.py. Sin verificar y Configurado aportan 0 %, Desarrollado 60 %, Probado 85 % y Aprobado 100 %. Solo se permite marcar Completado con aprobación. Un bloqueo no borra la evidencia previa.
- La media ponderada se calcula por horas de actividades dentro del paquete y paquetes dentro de la fase. El inventario usa peso unitario hasta estimar horas individuales. Las fases sin hijos deben mantenerse manuales. La fase de implementación incluye además el núcleo compartido en sus horas totales. Antes de activar su cálculo automático revisa la cobertura de ese trabajo.
- El plan interpola linealmente las fechas de cada fase si están completas, o las del proyecto. La proyección extrapola el ritmo medio desde el inicio. El Gantt usa intervalos de 7, 30 o 90 días. El cronograma indica precedencias sin desplazar fechas automáticamente.

## Validar y mantener

```sh
python -m unittest -v
npm --prefix frontend run build
python -m flask backup respaldo.bak
```

Las pruebas usan una base en memoria. La copia SQLite se restaura con el servidor detenido sustituyendo instance/auditx.db, después de preservar la versión existente. En PostgreSQL usa pg_dump instalado en el entorno de ejecución o los respaldos programados del proveedor. Restaura con pg_restore en una base aparte y verifica antes de cambiar DATABASE_URL. Mantén las copias cifradas fuera del repositorio.

## Despliegue en un servicio con Docker

Construye con `docker build -t auditx .`. Conecta el repositorio a un servicio de contenedores con HTTPS y PostgreSQL persistente. El Dockerfile ya compila Angular y arranca Gunicorn en PORT o 8000. GitHub Pages por sí solo no ejecuta la API.

- Configura PRODUCTION=1, SECRET_KEY aleatoria y estable de al menos 32 caracteres y DATABASE_URL de PostgreSQL con las opciones TLS de tu proveedor. No subas el archivo .env. Usa un proxy con HTTPS y limitación de intentos en /api/login.
- En una tarea de preparación con la misma imagen y variables ejecuta `python -m flask db upgrade` y `python -m flask seed`. En una consola privada interactiva crea el primer administrador con `python -m flask admin alex`.
- En despliegues posteriores respalda primero y aplica las migraciones una vez antes de iniciar los procesos. Comprueba ambos roles, exportaciones y datos de planificación en un entorno de ensayo antes de dar acceso al cliente. El contenedor no incluye pg_dump. Programa copias desde el proveedor o un equipo administrativo con el cliente PostgreSQL instalado.

El código y el inventario inicial de este repositorio son públicos. Nunca incluyas expedientes de auditoría, datos personales, claves ni evidencias privadas en seed.json.
