"""Agrupa las sesiones de PB-ODO-003 en sesiones clínicas confirmadas, una por atención (ADR, punto 4).

Ejecutor histórico = profesional de la atención (el dato real no existía); autor = autor de la primera fila.
Repetible: solo toca filas sin sesión. La inversa solo desvincula (no borra datos).
"""
from django.db import migrations


def backfill(apps, schema_editor):
    Intervention = apps.get_model('dentistry', 'TreatmentSessionModel')
    Session = apps.get_model('dentistry', 'ClinicalSessionModel')
    Encounter = apps.get_model('dentistry', 'EncounterModel')
    Item = apps.get_model('dentistry', 'TreatmentPlanItemModel')
    pending = Intervention.objects.filter(session__isnull=True).order_by('created_at', 'id')
    by_encounter: dict = {}
    for row in pending:
        by_encounter.setdefault(row.encounter_id, []).append(row)
    for encounter_id, rows in by_encounter.items():
        encounter = Encounter.objects.get(pk=encounter_id)
        first = rows[0]
        session = Session.objects.filter(encounter_id=encounter_id).first() or Session.objects.create(
            company_id=encounter.company_id, encounter_id=encounter_id, appointment_id=encounter.appointment_id,
            customer_id=encounter.customer_id, status='confirmed', attended_at=encounter.started_at,
            professional_id=encounter.professional_id, created_by=first.created_by,
            created_by_name=first.created_by_name, confirmed_by=first.created_by,
            confirmed_by_name=first.created_by_name, confirmed_at=first.created_at)
        for position, row in enumerate(rows):
            item = (Item.objects.filter(plan__company_id=row.company_id, lineage_id=row.lineage_id)
                    .order_by('-plan__version').first())
            row.session_id, row.position = session.pk, position
            if item is not None:
                row.item_id, row.piece, row.surfaces = item.pk, item.piece, item.surfaces
                row.procedure = row.procedure or item.description[:150]
            row.save(update_fields=['session', 'position', 'item_id', 'piece', 'surfaces', 'procedure'])


def unlink(apps, schema_editor):
    apps.get_model('dentistry', 'TreatmentSessionModel').objects.update(session=None)


class Migration(migrations.Migration):
    dependencies = [('dentistry', '0012_clinical_sessions')]
    operations = [migrations.RunPython(backfill, unlink)]
