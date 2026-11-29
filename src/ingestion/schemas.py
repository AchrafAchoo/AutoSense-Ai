from pydantic import BaseModel


class DocumentMeta(BaseModel):
    document_id: str
    titre: str
    type_doc: str
    famille: str
    modele: str | None = None
    version: str | None = None
    langue: str
    source: str
    licence: str
    groupes_acces: list[str]


class Chunk(BaseModel):
    document_id: str
    page: int
    element_id: str
    type_element: str
    text: str
    image_path: str | None = None
    groupes_acces: list[str]
