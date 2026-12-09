
class ServiceError(Exception):
    """Base exception for service-layer failures."""

    code = "service_error"
    default_message = "A service error occurred."

    def __init__(self, message: str | None = None):
        super().__init__(
            message if message is not None
            else self.default_message
        )


class UserNotFoundError(ServiceError):
    """The requested user does not exist."""

    code = "user_not_found"
    default_message = "User not found."


class InactiveUserError(ServiceError):
    """The user account is inactive."""

    code = "inactive_user"
    default_message = "User account is inactive."


class DocumentNotFoundError(ServiceError):
    """The document does not exist or is not owned."""

    code = "document_not_found"
    default_message = "Document not found."


class DocumentNotReadyError(ServiceError):
    """The document has no usable indexed content."""

    code = "document_not_ready"
    default_message = "Document is not ready for retrieval."


class ChatSessionNotFoundError(ServiceError):
    """The chat session does not exist or is not owned."""

    code = "chat_session_not_found"
    default_message = "Chat session not found."


class RAGExecutionError(ServiceError):
    """An unexpected RAG execution failure occurred."""

    code = "rag_execution_failed"
    default_message = "Unable to process the question."


class ChatPersistenceError(ServiceError):
    """Conversation persistence failed."""

    code = "chat_persistence_failed"
    default_message = "Unable to save the conversation."
