# Gestor de tareas

## Inicializar
Haz uso del comando para crear el entorno con python.

    python -m venv venv
    .\venv\Scripts\Activate.ps1

    pip install -r requirements.txt

## Ejecución
Aplica las migraciones de la base de datos e inicia el servidor de desarrollo:

    python manage.py migrate
    python manage.py runserver

### Clasificación de urgencia con IA (Gemini)

Al crear una tarea, el backend consulta a Gemini y guarda una urgencia
(`alta`, `media` o `baja`) junto con un motivo breve. La clave **no** se
guarda en el repositorio: se lee de un archivo `.env` local o de una
variable de entorno.

1. Copiá el archivo de ejemplo:

    Copy-Item .env.example .env

2. Abrí `.env` y completá tu clave:

    GEMINI_API_KEY=tu_clave_de_google_ai_studio
    GEMINI_MODEL=gemini-2.5-flash

3. Iniciá el servidor normalmente:

    python manage.py runserver

`python-dotenv` carga `.env` al iniciar Django. El archivo `.env` está en
`.gitignore`; el archivo de ejemplo `.env.example` sí se puede compartir.

También podés definir la variable directamente en la terminal, sin usar
`.env`:

    $env:GEMINI_API_KEY = "tu_clave"
    python manage.py runserver

Variables opcionales en `.env`:

    GEMINI_MODEL=gemini-2.5-flash
    GEMINI_TIMEOUT_MS=10000

Si no hay clave, si Gemini falla o si devuelve una respuesta inválida, la
tarea se crea igual con una clasificación de respaldo por palabras clave.
La urgencia solo se calcula al crear la tarea; editar el título no la vuelve
a clasificar.

## Pruebas y Uso
El proyecto incluye **26 pruebas automatizadas** con `APITestCase` que cubren API REST, autenticación JWT, autorización por roles, validación de entradas y clasificación de urgencia con IA (incluido el respaldo por reglas).

Ejecuta las pruebas con:

    python manage.py test

Una vez que el servidor esté activo, puedes acceder a la interfaz web en tu navegador:

    http://localhost:8000/

### Credenciales por defecto
* **Rol: Administrador**
* **Usuario:** `admin`
* **Contraseña:** `admin`

* **Rol: Usuario**
* **Usuario:** `usuario2`
* **Contraseña:** `usuario2`

Los usuarios estan añadidos en el archivo db.sqlite para pruebas, recuerda ignorarlo en el archivo **.gitignore** si no deseas subir TU base de datos.

### Notas de seguridad
- `.env` contiene la clave de Gemini y está excluido por `.gitignore`.
- `.env.example` solo incluye valores de ejemplo, sin credenciales reales.
- `DEBUG=True`, la `SECRET_KEY` fija y las credenciales de prueba son limitaciones académicas conscientes; no deben usarse en un despliegue real.

### Endpoints principales de la API (para Postman / Bruno)
* **Login (Obtener Token JWT):** `POST http://localhost:8000/api/login/` (también `POST /api/token/`)
* **Registro de usuarios:** `POST http://localhost:8000/api/register/`
* **Perfil del usuario autenticado:** `GET http://localhost:8000/api/perfil/`
* **Cerrar sesión (Invalidar Token):** `POST http://localhost:8000/api/logout/`
* **CRUD de Tareas:** `http://localhost:8000/api/tareas/`
* **Gestión de usuarios (Solo Admin - Listar):** `GET http://localhost:8000/api/admin/usuarios/`
* **Modificar rol o estado de un usuario (Solo Admin):** `PATCH http://localhost:8000/api/admin/usuarios/<id>/`

## Documentación del informe final
- `INFORME-FINAL.html`: informe principal, formato A4 listo para abrir en Word.
- `INFORME-FINAL.md`: copia editable con el mismo contenido.
- `arquitectura.svg` / `arquitectura.png`: diagrama de arquitectura editable e insertable.
- `INFORME-FINAL.pdf`: vista previa exportada (8 páginas).
