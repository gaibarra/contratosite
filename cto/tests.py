from datetime import timedelta
from types import SimpleNamespace

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Area, Campus, Contratos, Departamento, Partes, Regimen, Tipocontrato
from .views import calidad_segunda_parte, sexo_desde_curp


class CalidadHonorariosTests(TestCase):
    def setUp(self):
        self.sujeto = SimpleNamespace(personaParte=1, curp="ABCD010101HDFXXX09")

    def tipo_honorarios(self, tipo_id):
        return SimpleNamespace(
            id=tipo_id,
            enCalidadDe2='"EL PRESTADOR DE SERVICIOS"',
            enCalidadDe2f='"LA PRESTADORA DE SERVICIOS"',
        )

    def test_honorarios_usa_prestador_para_curp_masculina_en_cada_tipo(self):
        for tipo_id in (1, 2, 3):
            calidad, sexo = calidad_segunda_parte(self.tipo_honorarios(tipo_id), self.sujeto)
            self.assertEqual(sexo, "H")
            self.assertEqual(calidad, '"EL PRESTADOR DE SERVICIOS"')

    def test_honorarios_usa_prestadora_para_curp_femenina_normalizada(self):
        self.sujeto.curp = " abcd010101mdfxxx09 "

        calidad, sexo = calidad_segunda_parte(self.tipo_honorarios(3), self.sujeto)

        self.assertEqual(sexo, "M")
        self.assertEqual(calidad, '"LA PRESTADORA DE SERVICIOS"')

    def test_honorarios_rechaza_curp_sin_indicador_valido(self):
        self.sujeto.curp = "ABCD010101XDFXXX09"

        calidad, sexo = calidad_segunda_parte(self.tipo_honorarios(1), self.sujeto)

        self.assertIsNone(calidad)
        self.assertIsNone(sexo)

    def test_sexo_desde_curp_rechaza_longitud_incorrecta(self):
        self.assertIsNone(sexo_desde_curp("ABCD010101HDFXXX"))


class MisContratosViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("propietario", password="secreto")
        self.other_user = User.objects.create_user("otro", password="secreto")
        self.admin_user = User.objects.create_superuser("admin", "admin@example.com", "secreto")
        permission = Permission.objects.get(content_type__app_label="cto", codename="view_contratos")
        self.owner.user_permissions.add(permission)
        self.other_user.user_permissions.add(permission)

        campus = Campus(
            claveCampus="CAM", nombreCampus="Campus", direccionCampus="Dirección",
            directorCampus="Director", rdMin=1, rdMax=2, uc=self.owner,
        )
        campus.save()
        area = Area(
            idArea="ARE", nombreArea="Área", claveCampus=campus,
            responsableArea="Responsable", uc=self.owner,
        )
        area.save()
        departamento = Departamento(
            claveDepartamento="001", claveCampus=campus, claveArea=area,
            nombreDepartamento="Departamento", uc=self.owner,
        )
        departamento.save()
        regimen = Regimen(nombreRegimen="General", uc=self.owner)
        regimen.save()
        self.parte = Partes(
            claveDepartamento=departamento, regfiscalParte=regimen,
            nombresParte="Ana", apellidoPaternoParte="Propietaria", apellidoMaternoParte="Prueba",
            uc=self.owner,
        )
        self.parte.save()
        self.tipo = Tipocontrato(
            tipoContrato="Laboral", tituloContrato="Título", textoinicialContrato="Texto", uc=self.owner,
        )
        self.tipo.save()
        self.own_contract = self.create_contract(self.owner, "CAP")
        self.other_contract = self.create_contract(self.other_user, "AUT")

    def create_contract(self, creator, status):
        contrato = Contratos(
            tipocontrato=self.tipo, parte2=self.parte, enCalidadDe1="Patrón",
            enCalidadDe2="Trabajador", vhppContrato=100, status=status,
            datecontrato=timezone.now(), uc=creator,
        )
        contrato.save()
        return contrato

    def test_regular_user_only_sees_own_contracts(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse("cto:mis_contratos_list"))

        self.assertContains(response, f">{self.own_contract.id}<", html=False)
        self.assertNotContains(response, f">{self.other_contract.id}<", html=False)

    def test_contract_type_list_is_selected_by_url_not_global_marker(self):
        other_type = Tipocontrato(
            tipoContrato="Otro tipo", tituloContrato="Título", textoinicialContrato="Texto", marcatipoContrato=True,
            uc=self.owner,
        )
        other_type.save()
        self.client.force_login(self.owner)

        response = self.client.get(reverse("cto:contrato_list_tipo", args=[self.tipo.id]))

        self.assertContains(response, f">{self.own_contract.id}<", html=False)
        self.assertNotContains(response, other_type.tipoContrato)

    def test_legacy_type_endpoint_is_read_only(self):
        self.tipo.marcatipoContrato = True
        self.tipo.save()

        response = self.client.post(reverse("api:tipocontrato_detalle", args=[self.tipo.id]), {})

        self.assertEqual(response.status_code, 405)
        self.tipo.refresh_from_db()
        self.assertTrue(self.tipo.marcatipoContrato)

    def test_new_contract_without_explicit_type_is_rejected(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("cto:contrato_new"))

        self.assertRedirects(response, reverse("cto:contrato_list"))

    def test_filters_contracts_by_subject_date_type_and_status(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("cto:mis_contratos_list"), {
            "sujeto": "Ana Propietaria", "fecha_desde": (timezone.now() - timedelta(days=1)).date(),
            "fecha_hasta": timezone.now().date(), "tipo": self.tipo.id, "estado": "CAP",
        })

        self.assertContains(response, f">{self.own_contract.id}<", html=False)

    def test_regular_user_cannot_open_another_users_contract(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse("cto:mis_contratos_detalle", args=[self.other_contract.id]))

        self.assertEqual(response.status_code, 404)

    def test_superuser_sees_all_contracts_and_can_open_detail(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("cto:mis_contratos_list"))
        detail_response = self.client.get(reverse("cto:mis_contratos_detalle", args=[self.other_contract.id]))

        self.assertContains(response, f">{self.own_contract.id}<", html=False)
        self.assertContains(response, f">{self.other_contract.id}<", html=False)
        self.assertEqual(detail_response.status_code, 200)
        self.assertNotContains(detail_response, "Datos societarios")
        self.assertNotContains(detail_response, "Vehículo")
        self.assertNotContains(detail_response, "IVA y retenciones")
        self.assertContains(detail_response, self.other_user.username)
        self.assertNotContains(detail_response, "Pasos de autorización")

    def test_superuser_without_own_subject_can_open_global_contract_form(self):
        self.tipo.marcatipoContrato = True
        self.tipo.save()
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("cto:contrato_new_tipo", args=[self.tipo.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.parte.nombreParte)
