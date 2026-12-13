from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Tarea
from .services.urgencia import clasificar_urgencia

User = get_user_model()

PASSWORD = 'ClaveSegura123!'


@override_settings(GEMINI_API_KEY='')
class GestionTareasAdminTests(APITestCase):
    """Pruebas del listado de usuarios y de la asignación de tareas."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_test',
            email='admin_test@example.com',
            password=PASSWORD,
            rol='administrador',
        )
        self.juan = User.objects.create_user(
            username='juan_test',
            email='juan_test@example.com',
            password=PASSWORD,
            rol='usuario',
        )
        self.ana = User.objects.create_user(
            username='ana_test',
            email='ana_test@example.com',
            password=PASSWORD,
            rol='usuario',
        )
        self.inactivo = User.objects.create_user(
            username='inactivo_test',
            email='inactivo_test@example.com',
            password=PASSWORD,
            rol='usuario',
            is_active=False,
        )

    def autenticar(self, usuario):
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    # --- Listado de usuarios (panel de administración) ---

    def test_admin_lista_usuarios_incluye_is_active(self):
        self.autenticar(self.admin)

        response = self.client.get('/api/admin/usuarios/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('is_active', response.data[0])

    def test_usuario_normal_no_puede_listar_usuarios(self):
        self.autenticar(self.juan)

        response = self.client.get('/api/admin/usuarios/')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # --- Creación de tareas ---

    def test_admin_crea_tarea_para_otro_usuario(self):
        self.autenticar(self.admin)

        response = self.client.post(
            '/api/tareas/',
            {
                'titulo': 'Comprar pan',
                'descripcion': 'Encargo para Juan',
                'usuario_id': self.juan.id,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        tarea = Tarea.objects.get(pk=response.data['id'])
        self.assertEqual(tarea.usuario, self.juan)
        self.assertEqual(response.data['usuario_id'], self.juan.id)
        self.assertEqual(response.data['usuario_username'], 'juan_test')

    def test_usuario_normal_no_puede_asignar_tarea(self):
        self.autenticar(self.juan)

        response = self.client.post(
            '/api/tareas/',
            {'titulo': 'Intento', 'usuario_id': self.ana.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Tarea.objects.filter(titulo='Intento').exists())

    def test_usuario_normal_crea_tarea_para_si_mismo(self):
        self.autenticar(self.juan)

        response = self.client.post(
            '/api/tareas/', {'titulo': 'Mi tarea'}, format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        tarea = Tarea.objects.get(pk=response.data['id'])
        self.assertEqual(tarea.usuario, self.juan)

    def test_no_se_puede_asignar_a_usuario_inactivo(self):
        self.autenticar(self.admin)

        response = self.client.post(
            '/api/tareas/',
            {'titulo': 'Para inactivo', 'usuario_id': self.inactivo.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Tarea.objects.filter(titulo='Para inactivo').exists())

    def test_usuario_id_invalido_devuelve_400(self):
        self.autenticar(self.admin)

        response = self.client.post(
            '/api/tareas/',
            {'titulo': 'Tarea', 'usuario_id': 'abc'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('usuario_id', response.data)

    # --- Visibilidad de tareas ---

    def test_admin_ve_todas_las_tareas(self):
        Tarea.objects.create(titulo='De juan', usuario=self.juan)
        Tarea.objects.create(titulo='De admin', usuario=self.admin)
        self.autenticar(self.admin)

        response = self.client.get('/api/tareas/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        propietarios = {tarea['usuario_username'] for tarea in response.data}
        self.assertEqual(propietarios, {'juan_test', 'admin_test'})

    def test_usuario_normal_solo_ve_sus_tareas(self):
        Tarea.objects.create(titulo='De juan', usuario=self.juan)
        Tarea.objects.create(titulo='De ana', usuario=self.ana)
        self.autenticar(self.juan)

        response = self.client.get('/api/tareas/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['titulo'], 'De juan')

    # --- El admin puede completar y eliminar cualquier tarea ---

    def test_admin_puede_completar_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.admin)

        response = self.client.patch(
            f'/api/tareas/{tarea.id}/',
            {'completada': True},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        tarea.refresh_from_db()
        self.assertTrue(tarea.completada)

    def test_admin_no_puede_cambiar_titulo_al_completar_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.admin)

        response = self.client.patch(
            f'/api/tareas/{tarea.id}/',
            {'completada': True, 'titulo': 'Cambiada'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        tarea.refresh_from_db()
        self.assertFalse(tarea.completada)
        self.assertEqual(tarea.titulo, 'De juan')

    def test_admin_no_puede_editar_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.admin)

        response = self.client.patch(
            f'/api/tareas/{tarea.id}/',
            {'titulo': 'Cambiada por el admin'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        tarea.refresh_from_db()
        self.assertEqual(tarea.titulo, 'De juan')

    def test_admin_puede_eliminar_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.admin)

        response = self.client.delete(f'/api/tareas/{tarea.id}/')

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Tarea.objects.filter(pk=tarea.id).exists())

    def test_admin_puede_ver_detalle_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.admin)

        response = self.client.get(f'/api/tareas/{tarea.id}/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['usuario_username'], 'juan_test')

    def test_usuario_normal_no_puede_eliminar_tarea_ajena(self):
        tarea = Tarea.objects.create(titulo='De ana', usuario=self.ana)
        self.autenticar(self.juan)

        response = self.client.delete(f'/api/tareas/{tarea.id}/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Tarea.objects.filter(pk=tarea.id).exists())

    def test_patch_no_permite_reasignar_propietario(self):
        tarea = Tarea.objects.create(titulo='De juan', usuario=self.juan)
        self.autenticar(self.juan)

        response = self.client.patch(
            f'/api/tareas/{tarea.id}/',
            {'usuario_id': self.ana.id},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        tarea.refresh_from_db()
        self.assertEqual(tarea.usuario, self.juan)

    # --- Clasificación automática de urgencia al crear ---

    @patch('tareas.views.clasificar_urgencia')
    def test_crear_tarea_guarda_urgencia_clasificada_por_ia(self, mock_clasificar):
        mock_clasificar.return_value = {
            'urgencia': 'alta',
            'urgencia_motivo': 'Entrega para hoy.',
            'urgencia_origen': 'ia',
        }
        self.autenticar(self.juan)

        response = self.client.post(
            '/api/tareas/',
            {'titulo': 'Entregar informe hoy'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['urgencia'], 'alta')
        self.assertEqual(response.data['urgencia_motivo'], 'Entrega para hoy.')
        self.assertEqual(response.data['urgencia_origen'], 'ia')
        mock_clasificar.assert_called_once_with('Entregar informe hoy')

    @override_settings(GEMINI_API_KEY='')
    def test_crear_tarea_sin_clave_usa_reglas(self):
        self.autenticar(self.juan)

        response = self.client.post(
            '/api/tareas/',
            {'titulo': 'Rendir examen mañana'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['urgencia'], 'alta')
        self.assertEqual(response.data['urgencia_origen'], 'regla')

    @override_settings(GEMINI_API_KEY='')
    def test_cliente_no_puede_forzar_urgencia(self):
        self.autenticar(self.juan)

        response = self.client.post(
            '/api/tareas/',
            {
                'titulo': 'Ordenar escritorio',
                'urgencia': 'alta',
                'urgencia_motivo': 'Valor inventado por el cliente',
                'urgencia_origen': 'ia',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['urgencia'], 'baja')
        self.assertEqual(response.data['urgencia_origen'], 'regla')

    @override_settings(GEMINI_API_KEY='clave-de-prueba')
    @patch('tareas.services.urgencia._llamar_gemini')
    def test_servicio_usa_respaldo_si_gemini_falla(self, mock_llamar):
        mock_llamar.side_effect = RuntimeError('sin conexión')

        resultado = clasificar_urgencia('Ordenar escritorio')

        self.assertEqual(resultado['urgencia'], 'baja')
        self.assertEqual(resultado['urgencia_origen'], 'regla')

    @override_settings(GEMINI_API_KEY='clave-de-prueba')
    @patch('tareas.services.urgencia._llamar_gemini')
    def test_servicio_rechaza_urgencia_invalida(self, mock_llamar):
        mock_llamar.return_value = {
            'urgencia': 'crítica',
            'motivo': 'Valor fuera del conjunto permitido.',
        }

        resultado = clasificar_urgencia('Ordenar escritorio')

        self.assertEqual(resultado['urgencia'], 'baja')
        self.assertEqual(resultado['urgencia_origen'], 'regla')

    @patch('tareas.views.clasificar_urgencia')
    def test_editar_titulo_no_reclasifica(self, mock_clasificar):
        tarea = Tarea.objects.create(titulo='Original', usuario=self.juan)
        self.autenticar(self.juan)

        response = self.client.patch(
            f'/api/tareas/{tarea.id}/',
            {'titulo': 'Nuevo examen urgente'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_clasificar.assert_not_called()
        tarea.refresh_from_db()
        self.assertEqual(tarea.urgencia, 'media')


@override_settings(GEMINI_API_KEY='')
class AutenticacionTests(APITestCase):
    """Pruebas del ciclo de vida de los tokens JWT."""

    def setUp(self):
        self.usuario = User.objects.create_user(
            username='auth_test',
            email='auth_test@example.com',
            password=PASSWORD,
            rol='usuario',
        )

    def _login(self):
        return self.client.post(
            '/api/login/',
            {'username': 'auth_test', 'password': PASSWORD},
            format='json',
        )

    def test_login_valido_devuelve_tokens_y_usuario(self):
        response = self._login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(response.data['usuario']['username'], 'auth_test')
        self.assertEqual(response.data['usuario']['rol'], 'usuario')

    def test_login_invalido_devuelve_401(self):
        response = self.client.post(
            '/api/login/',
            {'username': 'auth_test', 'password': 'clave-incorrecta'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_token_renueva_access(self):
        login = self._login()

        response = self.client.post(
            '/api/token/refresh/',
            {'refresh': login.data['refresh']},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertNotEqual(response.data['access'], login.data['access'])

    def test_logout_invalida_refresh_token(self):
        login = self._login()
        refresh = login.data['refresh']

        logout = self.client.post(
            '/api/logout/',
            {'refresh': refresh},
            format='json',
        )
        self.assertEqual(logout.status_code, status.HTTP_200_OK)

        response = self.client.post(
            '/api/token/refresh/',
            {'refresh': refresh},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
