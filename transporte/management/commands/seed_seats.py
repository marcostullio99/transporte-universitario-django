from django.core.management.base import BaseCommand

from transporte.models import Seat


class Command(BaseCommand):
    help = "Cria ou atualiza os 42 assentos padrao do onibus."

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        for pair_number in range(1, 22):
            for suffix, side, position in (
                ("A", Seat.Side.LEFT, Seat.Position.WINDOW),
                ("B", Seat.Side.RIGHT, Seat.Position.AISLE),
            ):
                code = f"{pair_number:02d}{suffix}"
                defaults = {
                    "pair_number": pair_number,
                    "side": side,
                    "position": position,
                    "is_active": True,
                }
                seat, created = Seat.objects.update_or_create(
                    code=code,
                    defaults=defaults,
                )
                if created:
                    created_count += 1
                    self.stdout.write(self.style.SUCCESS(f"Criado assento {seat.code}."))
                else:
                    updated_count += 1
                    self.stdout.write(f"Assento {seat.code} ja estava configurado.")

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Carga concluida: {created_count} criados, {updated_count} atualizados."
            )
        )
