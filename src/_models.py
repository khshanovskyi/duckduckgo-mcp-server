from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """Model for search result data"""
    title: str = Field(description="Title of the search result")
    link: str = Field(description="URL of the search result")
    snippet: str = Field(description="Text snippet from the result")
    position: int = Field(description="Position in search results", ge=1)
