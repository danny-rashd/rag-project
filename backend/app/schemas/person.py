from pydantic import BaseModel


class PersonCreate(BaseModel):
    full_name: str
    affiliation: str | None = None
    nationality: str | None = None
    gender: str | None = None
    age: int | None = None
    home_address: str | None = None
    phone_number: str | None = None
    email_address: str | None = None
    passport_number: str | None = None
    drivers_license_number: str | None = None
    national_id_number: str | None = None
