from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth & Users ----------
class CompanyRegisterRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    industry_focus: Optional[str] = None
    address: Optional[str] = None
    contact_email: EmailStr
    contact_phone: Optional[str] = None
    admin_full_name: str = Field(min_length=2, max_length=150)
    admin_email: EmailStr
    admin_phone: Optional[str] = None
    admin_password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str
    new_password: str = Field(min_length=6, max_length=128)


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(min_length=6, max_length=128)
    role: Literal["admin", "technician", "supervisor"]
    department_id: Optional[int] = None


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    role: Optional[Literal["admin", "technician", "supervisor"]] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_id: int
    department_id: Optional[int] = None
    role: str
    full_name: str
    email: str
    phone: Optional[str] = None
    is_active: bool
    created_at: datetime


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    industry_focus: Optional[str] = None
    address: Optional[str] = None
    contact_email: str
    contact_phone: Optional[str] = None
    subscription_tier: str
    is_active: bool
    created_at: datetime


class CompanyUpdateRequest(BaseModel):
    name: Optional[str] = None
    industry_focus: Optional[str] = None
    address: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
    company: CompanyOut


# ---------- Departments ----------
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_id: int
    name: str
    description: Optional[str] = None
    created_at: datetime


# ---------- Industries ----------
class IndustryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None


class IndustryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_id: int
    name: str
    description: Optional[str] = None
    is_default: bool
    created_at: datetime


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = None


# ---------- Universal Work Categories & Standards ----------
class PhotoRequirement(BaseModel):
    evidence_type: Literal["before", "after", "during"]
    label: str
    min_count: int = 1
    required: bool = True


class MeasurementRequirement(BaseModel):
    key: str
    label: str
    unit: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    required: bool = True


class SensorRequirement(BaseModel):
    sensor_key: str
    sensor_name: str
    sensor_type: str
    unit: str
    min_acceptable: Optional[float] = None
    max_acceptable: Optional[float] = None
    required: bool = True


class ScoringWeights(BaseModel):
    image_evidence_quality: float = 20.0
    checklist_completion: float = 20.0
    visual_quality_verification: float = 20.0
    measurement_compliance: float = 15.0
    work_instruction_compliance: float = 10.0
    evidence_completeness: float = 15.0


class WorkCategoryCreate(BaseModel):
    department_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=200)
    industry: str = Field(min_length=2, max_length=150)
    work_type: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    default_asset_name: Optional[str] = None
    default_asset_code_prefix: Optional[str] = None
    work_instructions: Optional[str] = None
    required_photos: List[PhotoRequirement] = Field(default_factory=list)
    required_measurements: List[MeasurementRequirement] = Field(default_factory=list)
    applicable_standards: List[str] = Field(default_factory=list)
    expected_results: Optional[str] = None
    acceptable_ranges: Dict[str, Any] = Field(default_factory=dict)
    required_sensors: List[SensorRequirement] = Field(default_factory=list)
    scoring_weights: Optional[ScoringWeights] = None
    acceptance_criteria: Dict[str, Any] = Field(default_factory=dict)
    min_acceptable_score: float = Field(default=75.0, ge=0.0, le=100.0)
    supervisor_approval_required: bool = True


class WorkCategoryUpdate(BaseModel):
    department_id: Optional[int] = None
    name: Optional[str] = None
    industry: Optional[str] = None
    work_type: Optional[str] = None
    description: Optional[str] = None
    default_asset_name: Optional[str] = None
    default_asset_code_prefix: Optional[str] = None
    work_instructions: Optional[str] = None
    required_photos: Optional[List[PhotoRequirement]] = None
    required_measurements: Optional[List[MeasurementRequirement]] = None
    applicable_standards: Optional[List[str]] = None
    expected_results: Optional[str] = None
    acceptable_ranges: Optional[Dict[str, Any]] = None
    required_sensors: Optional[List[SensorRequirement]] = None
    scoring_weights: Optional[ScoringWeights] = None
    acceptance_criteria: Optional[Dict[str, Any]] = None
    min_acceptable_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    supervisor_approval_required: Optional[bool] = None
    is_active: Optional[bool] = None


class InspectionStandardCreate(BaseModel):
    work_category_id: int
    name: str
    standard_code: Optional[str] = None
    description: Optional[str] = None
    acceptance_criteria: Dict[str, Any] = Field(default_factory=dict)
    mandatory_pass_conditions: List[str] = Field(default_factory=list)


# ---------- Assets ----------
class AssetCreate(BaseModel):
    department_id: Optional[int] = None
    work_category_id: Optional[int] = None
    asset_code: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=200)
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    location: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ---------- Checklists ----------
class ChecklistItemCreate(BaseModel):
    item_order: int = 1
    item_name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    item_type: Literal["yes_no", "pass_fail", "text", "numeric", "dropdown", "image", "datetime", "notes"]
    is_required: bool = True
    options: List[str] = Field(default_factory=list)
    expected_result: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    unit: Optional[str] = None
    acceptance_criteria: Optional[str] = None


class ChecklistCreate(BaseModel):
    work_category_id: int
    title: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    items: List[ChecklistItemCreate] = Field(default_factory=list)


class ChecklistUpdate(BaseModel):
    work_category_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    items: Optional[List[ChecklistItemCreate]] = None


class ChecklistResponseItem(BaseModel):
    checklist_item_id: int
    response_value: Optional[str] = None
    numeric_value: Optional[float] = None
    notes: Optional[str] = None


class ChecklistSubmitRequest(BaseModel):
    responses: List[ChecklistResponseItem]


# ---------- Work Orders ----------
WORK_ORDER_STATUSES = Literal[
    "created",
    "assigned",
    "in_progress",
    "evidence_submitted",
    "ai_verification_processing",
    "quality_review_required",
    "approved",
    "rejected",
    "rework_required",
    "completed",
]


class WorkOrderCreate(BaseModel):
    department_id: Optional[int] = None
    work_category_id: int
    asset_id: Optional[int] = None
    title: str = Field(min_length=2, max_length=255)
    description: Optional[str] = None
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    work_instructions: Optional[str] = None
    required_evidence: Optional[List[Dict[str, Any]]] = None
    measurement_requirements: Optional[List[Dict[str, Any]]] = None
    acceptance_criteria: Optional[Dict[str, Any]] = None
    start_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    assigned_technician_id: Optional[int] = None
    assigned_supervisor_id: Optional[int] = None


class WorkOrderAssignRequest(BaseModel):
    technician_id: Optional[int] = None
    supervisor_id: Optional[int] = None
    notes: Optional[str] = None


class WorkOrderStatusUpdate(BaseModel):
    status: WORK_ORDER_STATUSES
    notes: Optional[str] = None


# ---------- IoT Devices & Readings ----------
class IoTSensorCreate(BaseModel):
    sensor_key: str
    sensor_name: str
    sensor_type: str
    unit: str
    min_acceptable: Optional[float] = None
    max_acceptable: Optional[float] = None
    is_required: bool = True


class IoTDeviceRegisterRequest(BaseModel):
    device_uid: str = Field(min_length=3, max_length=120)
    device_name: str = Field(min_length=2, max_length=200)
    device_type: Literal["esp32", "esp32_cam"] = "esp32"
    work_category_id: Optional[int] = None
    asset_id: Optional[int] = None
    assigned_work_order_id: Optional[int] = None
    firmware_version: Optional[str] = None
    sensors: List[IoTSensorCreate] = Field(default_factory=list)


class IoTDeviceConnectRequest(BaseModel):
    work_order_id: Optional[int] = None
    asset_id: Optional[int] = None
    ip_address: Optional[str] = None
    connection_status: Literal["online", "offline", "connecting", "error"] = "online"


class IoTSensorConfigUpdate(BaseModel):
    sensors: List[IoTSensorCreate]


class IoTReadingItem(BaseModel):
    sensor_key: str
    sensor_value: float
    unit: Optional[str] = None
    recorded_at: Optional[datetime] = None


class IoTReadingBatchIn(BaseModel):
    device_uid: str
    work_order_id: Optional[int] = None
    is_simulated: bool = False
    readings: List[IoTReadingItem]


# ---------- Supervisor Review ----------
class SupervisorReviewRequest(BaseModel):
    decision: Literal["approved", "rejected", "rework_required"]
    comments: Optional[str] = None
    rejection_reason: Optional[str] = None
    rework_instructions: Optional[str] = None
    mark_completed: bool = True


# ---------- Work Order Measurements & IoT Simulation ----------
class MeasurementEntryIn(BaseModel):
    measurement_key: str = Field(min_length=1, max_length=100)
    label: Optional[str] = None
    measured_value: float
    unit: Optional[str] = None
    notes: Optional[str] = None


class WorkOrderMeasurementsSubmitRequest(BaseModel):
    measurements: List[MeasurementEntryIn] = Field(min_length=1)


class IoTSimulateReadingRequest(BaseModel):
    work_order_id: Optional[int] = None
    readings: List[IoTReadingItem] = Field(default_factory=list)
