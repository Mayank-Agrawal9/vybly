from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cities.models import City


class SchemaAndSeedTests(APITestCase):
    def test_openapi_schema_swagger_and_redoc_endpoints(self):
        schema_resp = self.client.get("/api/schema/")
        self.assertEqual(schema_resp.status_code, status.HTTP_200_OK)

        docs_resp = self.client.get("/api/docs/")
        self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)

        redoc_resp = self.client.get("/api/redoc/")
        self.assertEqual(redoc_resp.status_code, status.HTTP_200_OK)

    def test_seed_initial_data_is_idempotent(self):
        call_command("seed_initial_data")
        call_command("seed_initial_data")
        self.assertEqual(City.objects.filter(slug="indore").count(), 1)
