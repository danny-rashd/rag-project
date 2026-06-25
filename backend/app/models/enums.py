import enum


class Modality(str, enum.Enum):
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    PCAP = "pcap"


class FileStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class WatchType(str, enum.Enum):
    FACE = "face"
    VOICEPRINT = "voiceprint"
    KEYWORD = "keyword"


class AlertType(str, enum.Enum):
    FACE_MATCH = "face_match"
    VOICE_PRINT = "voice_print"
    KEYWORD = "keyword"


class AlertStatus(str, enum.Enum):
    NEW = "new"
    DISMISSED = "dismissed"


class EntityType(str, enum.Enum):
    PERSON = "person"
    OBJECT = "object"
    LOCATION = "location"
    ORGANIZATION = "organization"
    TIME = "time"
    ACTION = "action"
    INTERACTION = "interaction"
    EVENT = "event"
    EMOTION = "emotion"
    RELATIONSHIP = "relationship"
    CONCEPT = "concept"
