from django.core.management.base import BaseCommand

from devices.models import Device


SEED_DEVICES = (
    {
        'device_id': 'RTR-CHN-001',
        'device_name': 'Chennai Core Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.10.1.1',
        'status': Device.Status.ONLINE,
        'location': 'Chennai',
    },
    {
        'device_id': 'RTR-BLR-002',
        'device_name': 'Bengaluru Edge Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.20.1.1',
        'status': Device.Status.ONLINE,
        'location': 'Bengaluru',
    },
    {
        'device_id': 'RTR-HYD-003',
        'device_name': 'Hyderabad Branch Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.30.1.1',
        'status': Device.Status.ONLINE,
        'location': 'Hyderabad',
    },
    {
        'device_id': 'RTR-CBE-004',
        'device_name': 'Coimbatore WAN Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.40.1.1',
        'status': Device.Status.OFFLINE,
        'location': 'Coimbatore',
    },
    {
        'device_id': 'RTR-MUM-005',
        'device_name': 'Mumbai Distribution Router',
        'device_type': Device.DeviceType.ROUTER,
        'ip_address': '10.50.1.1',
        'status': Device.Status.ONLINE,
        'location': 'Mumbai',
    },
    {
        'device_id': 'SW-CHN-001',
        'device_name': 'Chennai Access Switch',
        'device_type': Device.DeviceType.SWITCH,
        'ip_address': '10.10.2.10',
        'status': Device.Status.ONLINE,
        'location': 'Chennai',
    },
    {
        'device_id': 'SW-BLR-002',
        'device_name': 'Bengaluru Core Switch',
        'device_type': Device.DeviceType.SWITCH,
        'ip_address': '10.20.2.10',
        'status': Device.Status.ONLINE,
        'location': 'Bengaluru',
    },
    {
        'device_id': 'SW-HYD-003',
        'device_name': 'Hyderabad Access Switch',
        'device_type': Device.DeviceType.SWITCH,
        'ip_address': '10.30.2.10',
        'status': Device.Status.OFFLINE,
        'location': 'Hyderabad',
    },
    {
        'device_id': 'SW-CBE-004',
        'device_name': 'Coimbatore Distribution Switch',
        'device_type': Device.DeviceType.SWITCH,
        'ip_address': '10.40.2.10',
        'status': Device.Status.ONLINE,
        'location': 'Coimbatore',
    },
    {
        'device_id': 'SW-MUM-005',
        'device_name': 'Mumbai Access Switch',
        'device_type': Device.DeviceType.SWITCH,
        'ip_address': '10.50.2.10',
        'status': Device.Status.ONLINE,
        'location': 'Mumbai',
    },
    {
        'device_id': 'SRV-CHN-001',
        'device_name': 'Chennai Application Server',
        'device_type': Device.DeviceType.SERVER,
        'ip_address': '10.10.3.20',
        'status': Device.Status.ONLINE,
        'location': 'Chennai',
    },
    {
        'device_id': 'SRV-BLR-002',
        'device_name': 'Bengaluru Database Server',
        'device_type': Device.DeviceType.SERVER,
        'ip_address': '10.20.3.20',
        'status': Device.Status.OFFLINE,
        'location': 'Bengaluru',
    },
    {
        'device_id': 'SRV-HYD-003',
        'device_name': 'Hyderabad Backup Server',
        'device_type': Device.DeviceType.SERVER,
        'ip_address': '10.30.3.20',
        'status': Device.Status.ONLINE,
        'location': 'Hyderabad',
    },
    {
        'device_id': 'SRV-CBE-004',
        'device_name': 'Coimbatore Monitoring Server',
        'device_type': Device.DeviceType.SERVER,
        'ip_address': '10.40.3.20',
        'status': Device.Status.OFFLINE,
        'location': 'Coimbatore',
    },
    {
        'device_id': 'SRV-MUM-005',
        'device_name': 'Mumbai File Server',
        'device_type': Device.DeviceType.SERVER,
        'ip_address': '10.50.3.20',
        'status': Device.Status.ONLINE,
        'location': 'Mumbai',
    },
)


class Command(BaseCommand):
    help = 'Add the predefined NetPulse devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        for device_data in SEED_DEVICES:
            device_id = device_data['device_id']
            defaults = {
                key: value
                for key, value in device_data.items()
                if key != 'device_id'
            }
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults=defaults,
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(f'Created: {created_count}')
        self.stdout.write(f'Existing: {existing_count}')
        self.stdout.write(f'Current total: {Device.objects.count()}')
