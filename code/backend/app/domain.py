from datetime import date, datetime, timedelta, timezone
import re
from email_validator import validate_email, EmailNotValidError
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, StrictStr

TZ = timezone(timedelta(hours=8))
ACTIVE = ("PENDING", "WAITLISTED", "APPROVED")
ROOM_CODE_ERROR = "房間碼須為 6 位數字"
REGIONS = "臺北市 新北市 桃園市 臺中市 臺南市 高雄市 基隆市 新竹市 嘉義市 新竹縣 苗栗縣 彰化縣 南投縣 雲林縣 嘉義縣 屏東縣 宜蘭縣 花蓮縣 臺東縣 澎湖縣 金門縣 連江縣 其他地區".split()


class Problem(Exception):
    def __init__(self, message, status=400, fields=None):
        self.message, self.status, self.fields = message, status, fields or {}


def require(condition, message, status=400):
    if not condition:
        raise Problem(message, status)


def now():
    # MySQL's existing schema stores naive Asia/Taipei DATETIME.
    return datetime.now(TZ).replace(tzinfo=None, microsecond=0)


def millis(value):
    return int(value.replace(tzinfo=TZ).timestamp() * 1000) if value else None


def clean(value):
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def text_error(value, minimum, maximum, multiline=False):
    value = clean(value)
    if not minimum <= len(value) <= maximum:
        return f"請輸入 {minimum}～{maximum:,} 字"
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value) or (not multiline and "\n" in value):
        return "請移除換行或不支援的控制字元"


def email(value):
    value = value.strip()
    try:
        require(len(value) <= 254, "Email 最多 254 字")
        validate_email(value, check_deliverability=False, allow_smtputf8=True)
    except (EmailNotValidError, Problem):
        raise Problem("請輸入有效的單一 Email", 422, {"email": "請輸入有效的單一 Email"})
    return value


def room_code_error(value):
    # G07: ASCII digits only; a string so leading zeros survive.
    if not re.fullmatch(r"[0-9]{6}", value):
        return ROOM_CODE_ERROR


def password_error(value):
    if not 15 <= len(value) <= 64 or not value.strip():
        return "密碼須為 15～64 字，且不能全部是空白；空格會保留。"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegistrationInput(Input):
    name: StrictStr
    nickname: StrictStr
    email: StrictStr
    password: StrictStr
    confirmPassword: StrictStr
    birthday: StrictStr
    gender: StrictStr


class LoginInput(Input):
    email: StrictStr
    password: StrictStr


class MailInput(Input):
    email: StrictStr


class TokenInput(Input):
    token: StrictStr


class ResetInput(TokenInput):
    password: StrictStr
    confirmPassword: StrictStr


class ProfileInput(Input):
    nickname: StrictStr | None = None
    bio: StrictStr | None = None
    city: StrictStr | None = None


class NameInput(Input):
    name: StrictStr


class EmailChangeInput(Input):
    password: StrictStr
    email: StrictStr


class EventInput(Input):
    title: StrictStr = ""
    description: StrictStr = ""
    location: StrictStr = ""
    region: StrictStr = ""
    type: StrictStr = ""
    approvalMode: StrictStr = ""
    categories: list[StrictStr] = []
    capacity: StrictStr | StrictInt = ""
    startAt: StrictStr = ""
    endAt: StrictStr = ""
    regStartAt: StrictStr = ""
    regEndAt: StrictStr = ""
    visibility: StrictStr = "PUBLIC"
    roomCode: StrictStr = ""


class RoomInput(Input):
    code: StrictStr


class RoomCheckInput(Input):
    code: StrictStr
    eventId: StrictStr | None = None


class EventWrite(Input):
    values: EventInput
    publish: StrictBool = False
    # The event version the editor loaded; editing an existing event needs it (stale copies are refused).
    version: StrictInt | None = None


class ReviewInput(Input):
    decision: StrictStr
    reason: StrictStr = ""


class ShareInput(Input):
    rating: StrictInt
    text: StrictStr = ""


def share_values(values):
    errors = {}
    if not 1 <= values.rating <= 5:
        errors["rating"] = "請選擇 1～5 顆星"
    if message := text_error(values.text, 0, 300, True):
        errors["text"] = message
    if errors:
        raise Problem(next(iter(errors.values())), 422, errors)
    return dict(rating=values.rating, text=clean(values.text))


def registration_values(values):
    errors = {}
    for key, maximum in (("name", 50), ("nickname", 30)):
        if message := text_error(getattr(values, key), 1, maximum):
            errors[key] = message
    if message := password_error(values.password):
        errors["password"] = message
    if values.password != values.confirmPassword:
        errors["confirmPassword"] = "兩次密碼不一致"
    if values.gender not in ("MALE", "FEMALE", "OTHER"):
        errors["gender"] = "請選擇性別"
    try:
        require(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", values.birthday)), "生日格式不符")
        birthday = date.fromisoformat(values.birthday)
        today = now().date()
        age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
        require(age >= 18, "須年滿 18 歲")
    except (ValueError, Problem):
        errors["birthday"] = "請填寫有效生日；註冊當日須年滿 18 歲"
        birthday = None
    address = email(values.email)
    if errors:
        raise Problem(next(iter(errors.values())), 422, errors)
    return dict(real_name=clean(values.name), display_name=clean(values.nickname), email=address,
                birth_date=birthday, gender=values.gender)


def event_values(values, publish, allowed_categories):
    errors, result = {}, {}
    for key, maximum in (("title", 100), ("description", 5000), ("location", 200)):
        needed = publish or key == "title"
        if needed or getattr(values, key):
            if message := text_error(getattr(values, key), int(needed), maximum, key == "description"):
                errors[key] = message
        result[key] = clean(getattr(values, key)) or None
    for key, column, allowed in (("region", "region", REGIONS), ("type", "event_type", ("SOCIAL", "FORMAL")),
                                  ("approvalMode", "approval_mode", ("AUTO", "MANUAL"))):
        value = getattr(values, key)
        if (publish or value) and value not in allowed:
            errors[key] = "請選擇有效的選項"
        result[column] = value or None
    categories = list(dict.fromkeys(values.categories))
    if (publish and not categories) or len(categories) > 3 or any(c not in allowed_categories for c in categories):
        errors["categories"] = "請選擇 1～3 個有效的活動分類"
    cap = str(values.capacity)
    result["capacity"] = None
    if values.visibility == "INVITATION_ONLY":
        if cap:
            errors["capacity"] = "指定名單活動不設人數上限"
    elif publish or cap:
        if not re.fullmatch(r"[0-9]{1,4}", cap) or not 1 <= int(cap) <= 9999:
            errors["capacity"] = "人數上限須為 1～9,999 的整數"
        else:
            result["capacity"] = int(cap)
    for key, column in (("startAt", "start_at"), ("endAt", "end_at"), ("regStartAt", "registration_start_at"), ("regEndAt", "registration_end_at")):
        value = getattr(values, key)
        result[column] = None
        if publish or value:
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
                    raise ValueError()
                result[column] = datetime.strptime(value, "%Y-%m-%dT%H:%M")
            except ValueError:
                errors[key] = "請填寫有效的日期與時間"
    start, end, reg_start, reg_end = [result[c] for c in ("start_at", "end_at", "registration_start_at", "registration_end_at")]
    if start and end and end <= start:
        errors["endAt"] = "活動結束須晚於開始時間"
    if reg_start and reg_end and reg_end <= reg_start:
        errors["regEndAt"] = "報名結束須晚於報名開始"
    if start and reg_end and reg_end > start - timedelta(minutes=90):
        errors["regEndAt"] = "報名須在活動開始至少 90 分鐘前截止"
    result["visibility"] = values.visibility
    code = values.roomCode.strip()
    if values.visibility not in ("PUBLIC", "PRIVATE_ROOM", "INVITATION_ONLY"):
        errors["visibility"] = "請選擇有效的存取模式"
    elif values.visibility == "PRIVATE_ROOM":
        if publish or code:
            if message := room_code_error(code):
                errors["roomCode"] = message
    elif code:
        errors["roomCode"] = "只有私人房間活動需要房間碼"
    if errors:
        raise Problem(next(iter(errors.values())), 422, errors)
    return result, categories


def event_status(event, at=None):
    at = at or now()
    if event["status"] in ("CANCELLED", "TAKEN_DOWN"):
        return event["status"]
    if not event["published_at"]:
        return "DRAFT"
    for column, status in (("end_at", "ENDED"), ("start_at", "ONGOING")):
        if at >= event[column]:
            return status
    if at >= event["start_at"] - timedelta(minutes=30):
        return "CHECKIN_OPEN"
    if event["registration_closed_early_at"] or at >= event["registration_end_at"]:
        return "CLOSED"
    return "SCHEDULED" if at < event["registration_start_at"] else "OPEN"


def invitation_window_open(event):
    # Drafts have no times yet; published events close at check-in (FR-029).
    if event["deleted_at"] or event["status"] in ("CANCELLED", "TAKEN_DOWN"):
        return False
    return not event["start_at"] or now() < event["start_at"] - timedelta(minutes=30)


def can_review(event):
    return event["published_at"] and not event["deleted_at"] and event["status"] not in ("CANCELLED", "TAKEN_DOWN") and now() < event["start_at"] - timedelta(minutes=30)
