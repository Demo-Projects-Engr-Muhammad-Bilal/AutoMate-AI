"""Import every model so Base.metadata knows all tables."""

from app.models.admin import AdminUser
from app.models.conversation import Conversation, Message
from app.models.knowledge import DocumentChunk, KnowledgeDocument
from app.models.test_drive import TestDriveRequest
from app.models.vehicle import Vehicle

__all__ = ["AdminUser", "Conversation", "Message", "DocumentChunk", "KnowledgeDocument", "TestDriveRequest", "Vehicle"]
