from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.services.file_browser import (
    MAX_PATH_LENGTH,
    MAX_TEXT_BYTES,
    DirectoryListing,
    EntryKind,
    FileEntry,
    TextEncoding,
    TextFile,
)


class FileEntryResponse(BaseModel):
    name: str
    path: str = Field(description="Relative to the server folder, / separated")
    kind: EntryKind = Field(description="link: a link or junction, never followed")
    size: int | None = Field(description="Bytes; null for folders and links")
    modified: datetime | None
    text: bool = Field(description="Shown and edited as text (by its extension)")

    @classmethod
    def build(cls, entry: FileEntry) -> "FileEntryResponse":
        return cls(
            name=entry.name,
            path=entry.path,
            kind=entry.kind,
            size=entry.size,
            modified=entry.modified,
            text=entry.text,
        )


class DirectoryResponse(BaseModel):
    server_id: str
    path: str = Field(description='"" for the server folder itself')
    entries: list[FileEntryResponse] = Field(description="Folders first, then files, by name")
    truncated: bool = Field(description="The folder holds more entries than listed")

    @classmethod
    def build(cls, server_id: str, listing: DirectoryListing) -> "DirectoryResponse":
        return cls(
            server_id=server_id,
            path=listing.path,
            entries=[FileEntryResponse.build(entry) for entry in listing.entries],
            truncated=listing.truncated,
        )


class FileContentResponse(BaseModel):
    server_id: str
    path: str
    content: str = Field(description="Line endings as \n")
    size: int = Field(description="Bytes on disk")
    modified: datetime
    encoding: TextEncoding
    crlf: bool = Field(description="The file uses Windows line endings")
    version: str = Field(description="Changes whenever the file changes")

    @classmethod
    def build(cls, server_id: str, text: TextFile) -> "FileContentResponse":
        return cls(
            server_id=server_id,
            path=text.path,
            content=text.content,
            size=text.size,
            modified=text.modified,
            encoding=text.encoding,
            crlf=text.crlf,
            version=text.version,
        )


class FileWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=MAX_PATH_LENGTH)
    content: str = Field(max_length=MAX_TEXT_BYTES, description="Line endings as \\n")
    base_version: str | None = Field(
        max_length=64,
        description="The version that was read; null to create a new file",
    )


class FolderCreateRequest(BaseModel):
    path: str = Field(min_length=1, max_length=MAX_PATH_LENGTH)


class RenameRequest(BaseModel):
    path: str = Field(min_length=1, max_length=MAX_PATH_LENGTH)
    new_name: str = Field(min_length=1, max_length=255, description="A name, not a path")
