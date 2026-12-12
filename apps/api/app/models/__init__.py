"""Import every model so Base.metadata knows all tables."""

from app.models.admin import AdminUser
from app.models.conversation import Conversation, ConversationEvent, CustomerMemory, Message
from app.models.knowledge import DocumentChunk, KnowledgeDocument
from app.models.rate_limit import RateLimitCounter
from app.models.test_drive import TestDriveRequest
from app.models.vehicle import Vehicle
from app.models.whatsapp import WhatsAppMessage

__all__ = ["AdminUser", "Conversation", "ConversationEvent", "Message", "DocumentChunk", "KnowledgeDocument", "TestDriveRequest", "Vehicle", "WhatsAppMessage", "RateLimitCounter", "CustomerMemory"]
