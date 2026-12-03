from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device
from .management.commands.seed_devices import SEED_DEVICES


class DeviceModelTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(
            device_id='RTR-001',
            device_name='Core Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.168.1.1',
            location='Main Office',
        )

    def test_status_defaults_to_online(self):
        self.assertEqual(self.device.status, Device.Status.ONLINE)

    def test_device_id_must_be_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Device.objects.create(
                    device_id=self.device.device_id,
                    device_name='Duplicate Router',
                    device_type=Device.DeviceType.ROUTER,
                    ip_address='192.168.1.2',
                    location='Main Office',
                )

    def test_string_representation(self):
        self.assertEqual(str(self.device), 'RTR-001 - Core Router')


class DeviceAdminTests(TestCase):
    def test_device_is_registered_with_expected_admin_configuration(self):
        self.assertIsInstance(admin.site._registry[Device], DeviceAdmin)
        device_admin = admin.site._registry[Device]
        self.assertEqual(
            device_admin.list_display,
            (
                'device_id',
                'device_name',
                'device_type',
                'ip_address',
                'status',
                'location',
            ),
        )
        self.assertEqual(
            device_admin.search_fields,
            ('device_id', 'device_name', 'ip_address'),
        )
        self.assertEqual(device_admin.list_filter, ('device_type', 'status'))
        self.assertEqual(device_admin.ordering, ('device_id',))

    def test_admin_search_and_filters_return_matching_devices(self):
        self.client.force_login(
            get_user_model().objects.create_superuser(
                username='admin-test',
                email='admin-test@example.com',
                password='test-password-not-used-outside-tests',
            )
        )
        Device.objects.create(
            device_id='RTR-ADMIN-001',
            device_name='Admin Search Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.168.10.1',
            location='Admin Test Site',
            status=Device.Status.ONLINE,
        )
        Device.objects.create(
            device_id='SW-ADMIN-002',
            device_name='Admin Filter Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='192.168.10.2',
            location='Admin Test Site',
            status=Device.Status.OFFLINE,
        )

        search_response = self.client.get(
            reverse('admin:devices_device_changelist'),
            {'q': 'Admin Search Router'},
        )
        filter_response = self.client.get(
            reverse('admin:devices_device_changelist'),
            {
                'device_type__exact': Device.DeviceType.SWITCH,
                'status__exact': Device.Status.OFFLINE,
            },
        )

        self.assertEqual(search_response.status_code, 200)
        self.assertContains(search_response, 'RTR-ADMIN-001')
        self.assertNotContains(search_response, 'SW-ADMIN-002')
        self.assertEqual(filter_response.status_code, 200)
        self.assertContains(filter_response, 'SW-ADMIN-002')
        self.assertNotContains(filter_response, 'RTR-ADMIN-001')


class DeviceDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Device.objects.create(
            device_id='RTR-001',
            device_name='Core Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.168.1.1',
            location='Main Office',
            status=Device.Status.ONLINE,
        )
        Device.objects.create(
            device_id='SW-002',
            device_name='Floor Switch',
            device_type=Device.DeviceType.SWITCH,
            ip_address='192.168.1.2',
            location='Main Office',
            status=Device.Status.OFFLINE,
        )
        Device.objects.create(
            device_id='SRV-003',
            device_name='Backup Server',
            device_type=Device.DeviceType.SERVER,
            ip_address='10.0.0.3',
            location='Data Center',
            status=Device.Status.ONLINE,
        )

    def test_dashboard_shows_dynamic_device_counts(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_devices'], 3)
        self.assertEqual(response.context['online_devices'], 2)
        self.assertEqual(response.context['offline_devices'], 1)
        self.assertEqual(response.context['location_count'], 2)

    def test_inventory_lists_device_fields_and_admin_add_link(self):
        response = self.client.get('/devices/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'RTR-001')
        self.assertContains(response, 'Core Router')
        self.assertContains(response, '192.168.1.1')
        self.assertContains(response, 'Main Office')
        self.assertContains(response, '/admin/devices/device/add/')

    def test_search_matches_name_id_ip_and_location(self):
        for search in ('Backup', 'SW-002', '10.0.0.3', 'Main Office'):
            with self.subTest(search=search):
                response = self.client.get('/devices/', {'q': search})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['devices'])
                self.assertContains(response, 'name="q"')

        response = self.client.get('/devices/', {'q': 'does-not-exist'})
        self.assertEqual(list(response.context['devices']), [])
        self.assertContains(response, 'No devices match your filters')

    def test_type_and_status_filters_can_be_combined(self):
        response = self.client.get(
            '/devices/',
            {'device_type': Device.DeviceType.ROUTER, 'status': Device.Status.ONLINE},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['devices'].values_list('device_id', flat=True)),
            ['RTR-001'],
        )
        self.assertEqual(
            response.context['selected_device_type'],
            Device.DeviceType.ROUTER,
        )
        self.assertEqual(response.context['selected_status'], Device.Status.ONLINE)

    def test_invalid_filter_values_are_ignored(self):
        response = self.client.get(
            '/devices/',
            {'device_type': '<script>', 'status': '<script>'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['devices'].count(), 3)
        self.assertEqual(response.context['selected_device_type'], '')
        self.assertEqual(response.context['selected_status'], '')


class EmptyDeviceDashboardTests(TestCase):
    def test_dashboard_counts_and_inventory_empty_state(self):
        dashboard_response = self.client.get('/')
        inventory_response = self.client.get('/devices/')

        self.assertEqual(dashboard_response.context['total_devices'], 0)
        self.assertEqual(dashboard_response.context['online_devices'], 0)
        self.assertEqual(dashboard_response.context['offline_devices'], 0)
        self.assertEqual(dashboard_response.context['location_count'], 0)
        self.assertEqual(inventory_response.status_code, 200)
        self.assertContains(inventory_response, 'No devices have been added yet')


class SeedDevicesCommandTests(TestCase):
    def run_seed_command(self):
        output = StringIO()
        call_command('seed_devices', stdout=output)
        return output.getvalue()

    def test_seed_creates_expected_devices_and_is_idempotent(self):
        first_output = self.run_seed_command()

        self.assertIn('Created: 15', first_output)
        self.assertIn('Existing: 0', first_output)
        self.assertIn('Current total: 15', first_output)
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(
            Device.objects.filter(status=Device.Status.ONLINE).count(),
            11,
        )
        self.assertEqual(
            Device.objects.filter(status=Device.Status.OFFLINE).count(),
            4,
        )
        self.assertEqual(
            Device.objects.values('location').distinct().count(),
            5,
        )
        self.assertEqual(
            Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(),
            5,
        )
        self.assertEqual(
            Device.objects.filter(device_type=Device.DeviceType.SWITCH).count(),
            5,
        )
        self.assertEqual(
            Device.objects.filter(device_type=Device.DeviceType.SERVER).count(),
            5,
        )
        self.assertEqual(
            Device.objects.filter(location='Chennai').count(),
            3,
        )
        self.assertEqual(
            Device.objects.filter(device_name__icontains='database').count(),
            1,
        )

        second_output = self.run_seed_command()

        self.assertIn('Created: 0', second_output)
        self.assertIn('Existing: 15', second_output)
        self.assertIn('Current total: 15', second_output)
        self.assertEqual(Device.objects.count(), 15)

    def test_seed_preserves_existing_matching_device_and_other_records(self):
        Device.objects.create(
            device_id=SEED_DEVICES[0]['device_id'],
            device_name='Learner Customized Router',
            device_type=Device.DeviceType.ROUTER,
            ip_address='192.168.99.1',
            status=Device.Status.OFFLINE,
            location='Learner Lab',
        )
        Device.objects.create(
            device_id='LEARNER-001',
            device_name='Learner-Owned Device',
            device_type=Device.DeviceType.SERVER,
            ip_address='192.168.99.2',
            status=Device.Status.ONLINE,
            location='Learner Lab',
        )

        output = self.run_seed_command()

        self.assertIn('Created: 14', output)
        self.assertIn('Existing: 1', output)
        self.assertIn('Current total: 16', output)
        self.assertEqual(Device.objects.count(), 16)
        customized = Device.objects.get(device_id=SEED_DEVICES[0]['device_id'])
        self.assertEqual(customized.device_name, 'Learner Customized Router')
        self.assertEqual(customized.ip_address, '192.168.99.1')
        self.assertEqual(customized.status, Device.Status.OFFLINE)
        self.assertEqual(customized.location, 'Learner Lab')
        self.assertTrue(Device.objects.filter(device_id='LEARNER-001').exists())
