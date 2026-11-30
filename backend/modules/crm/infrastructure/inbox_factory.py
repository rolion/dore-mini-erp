"""Armado del servicio de la bandeja (composición de repositorios y adaptadores). Lo usan la API y el autovínculo."""
from modules.crm.application.inbox_services import InboxService
from modules.crm.application.opportunity_services import OpportunityService
from modules.crm.infrastructure.adapters import (
    ConversationInboxAdapter,
    CustomerDirectoryAdapter,
    CustomerGatewayAdapter,
    ModuleAvailabilityAdapter,
    OrderGatewayAdapter,
    UserDirectoryAdapter,
    system_clock,
)
from modules.crm.infrastructure.django.repositories import (
    DjangoBoardRepository,
    DjangoLeadRepository,
    DjangoOpportunityRepository,
)


def inbox_service(company_id) -> InboxService:
    """La empresa sale siempre del usuario autenticado (o del mensaje guardado), nunca del cuerpo de la petición."""
    customers, opportunities = CustomerGatewayAdapter(company_id), DjangoOpportunityRepository(company_id)
    leads, users = DjangoLeadRepository(company_id), UserDirectoryAdapter(company_id)
    return InboxService(
        inbox=ConversationInboxAdapter(company_id), customers=customers,
        customer_directory=CustomerDirectoryAdapter(company_id), leads=leads, opportunities=opportunities,
        users=users, opportunity_service=OpportunityService(
            opportunities=opportunities, boards=DjangoBoardRepository(company_id), leads=leads,
            customers=customers, users=users, orders=OrderGatewayAdapter(company_id),
            availability=ModuleAvailabilityAdapter(company_id), clock=system_clock))
