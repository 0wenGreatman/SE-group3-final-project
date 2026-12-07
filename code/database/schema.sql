-- =====================================================================
-- 活動報名與社交揪團平台：MySQL 建表腳本
--
-- 依據：軟體需求分析文件「參、四、實體關聯圖與資料字典」
--       （_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/system-er-model.mmd）
-- 資料表與欄位以 ER Model 為準，共 28 張表；另依「（8）邏輯資料字典」、FORM-1.0
-- 與 system-er-model.md「實體與主要資料」表，補上 ER 圖未畫出的業務欄位，
-- 這些欄位都標示「資料字典補充」或「實體表補充」。
-- 欄位長度、允許值與可空規則取自同文件的 FORM-1.0 與資料字典。
--
-- 執行方式：mysql -u root -p < code/database/schema.sql
-- 注意：此腳本會先刪除同名資料庫，會清空裡面所有資料。
-- =====================================================================

DROP DATABASE IF EXISTS event_registration;
CREATE DATABASE event_registration
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE event_registration;

-- 所有時間以台灣時間（Asia/Taipei）儲存與比較（G06）
SET time_zone = '+08:00';

-- ---------------------------------------------------------------------
-- 識別值：G04 規定為系統核發的不透明字串，這裡統一用 VARCHAR(36)，可放 UUID。
-- 外鍵一律不設 ON DELETE CASCADE：需求規定重要歷史不得靠物理刪除繞過規則（約束 16）。
-- ---------------------------------------------------------------------


-- =====================================================================
-- （1）帳號與主辦權
-- =====================================================================

CREATE TABLE `user` (
  user_id           VARCHAR(36)  NOT NULL,
  email             VARCHAR(254) NOT NULL,                -- G02
  password_hash     VARCHAR(255) NOT NULL,                -- 只存安全雜湊（G03）
  real_name         VARCHAR(50)  NOT NULL,                -- F01：1～50 字
  display_name      VARCHAR(30)  NOT NULL,                -- F01／F05：1～30 字
  bio               VARCHAR(100) NULL,                    -- F05：選填，0～100 字
  gender            VARCHAR(10)  NOT NULL,                -- 男／女／其它
  birth_date        DATE         NOT NULL,
  city              VARCHAR(10)  NULL,                    -- F05：選填，G05 縣市
  platform_role     VARCHAR(10)  NOT NULL DEFAULT 'USER',
  account_status    VARCHAR(10)  NOT NULL DEFAULT 'ACTIVE',
  email_verified_at DATETIME     NULL,
  PRIMARY KEY (user_id),
  UNIQUE KEY uk_user_email (email),
  CONSTRAINT chk_user_gender CHECK (gender IN ('MALE', 'FEMALE', 'OTHER')),
  CONSTRAINT chk_user_city CHECK (city IN (
    '臺北市', '新北市', '桃園市', '臺中市', '臺南市', '高雄市', '基隆市', '新竹市',
    '嘉義市', '新竹縣', '苗栗縣', '彰化縣', '南投縣', '雲林縣', '嘉義縣', '屏東縣',
    '宜蘭縣', '花蓮縣', '臺東縣', '澎湖縣', '金門縣', '連江縣', '其他地區')),
  CONSTRAINT chk_user_platform_role CHECK (platform_role IN ('USER', 'ADMIN')),
  CONSTRAINT chk_user_account_status CHECK (account_status IN ('ACTIVE', 'SUSPENDED'))
) ENGINE = InnoDB COMMENT = '會員';

CREATE TABLE email_verification (
  verification_id VARCHAR(36)  NOT NULL,
  user_id         VARCHAR(36)  NOT NULL,
  target_email    VARCHAR(254) NOT NULL,                  -- 待驗證的 Email
  purpose         VARCHAR(20)  NOT NULL,                  -- 註冊驗證／Email 變更
  token_hash      VARCHAR(255) NOT NULL,
  expires_at      DATETIME     NOT NULL,                  -- 30 分鐘到期
  used_at         DATETIME     NULL,
  PRIMARY KEY (verification_id),
  UNIQUE KEY uk_email_verification_token (token_hash),
  KEY idx_email_verification_user (user_id),
  CONSTRAINT fk_email_verification_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT chk_email_verification_purpose CHECK (purpose IN ('REGISTRATION', 'EMAIL_CHANGE'))
) ENGINE = InnoDB COMMENT = 'Email 驗證憑證';

-- user_id 不設唯一，保留同一會員的多筆重設歷史（約束 17）
CREATE TABLE password_reset (
  reset_id       VARCHAR(36)  NOT NULL,
  user_id        VARCHAR(36)  NOT NULL,
  target_email   VARCHAR(254) NOT NULL,
  token_hash     VARCHAR(255) NOT NULL,
  issued_at      DATETIME     NOT NULL,
  expires_at     DATETIME     NOT NULL,
  used_at        DATETIME     NULL,
  invalidated_at DATETIME     NULL,
  PRIMARY KEY (reset_id),
  UNIQUE KEY uk_password_reset_token (token_hash),
  KEY idx_password_reset_user (user_id),
  CONSTRAINT fk_password_reset_user FOREIGN KEY (user_id) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '密碼重設憑證';


-- =====================================================================
-- （4）獨立時間調查（time_poll 需先於 event 建立，因 event.source_poll_id 參照它）
-- =====================================================================

CREATE TABLE time_poll (
  poll_id     VARCHAR(36)  NOT NULL,
  creator_id  VARCHAR(36)  NOT NULL,
  title       VARCHAR(100) NOT NULL,                      -- F17：1～100 字
  description VARCHAR(2000) NULL,                         -- 資料字典補充；F17：選填，0～2,000 字
  access_mode VARCHAR(20)  NOT NULL,
  opened_at   DATETIME     NOT NULL,
  deadline_at DATETIME     NOT NULL,
  PRIMARY KEY (poll_id),
  KEY idx_time_poll_creator (creator_id),
  CONSTRAINT fk_time_poll_creator FOREIGN KEY (creator_id) REFERENCES `user` (user_id),
  CONSTRAINT chk_time_poll_access_mode CHECK (access_mode IN ('PUBLIC', 'PRIVATE_ROOM', 'INVITATION_ONLY'))
) ENGINE = InnoDB COMMENT = '時間調查';

-- 每個調查 1～5 個不同日期，數量上限由後端檢查（約束 11）
CREATE TABLE poll_date (
  poll_date_id   VARCHAR(36) NOT NULL,
  poll_id        VARCHAR(36) NOT NULL,
  candidate_date DATE        NOT NULL,
  range_start    TIME        NOT NULL,                    -- 00:00～23:30
  range_end      TIME        NOT NULL,                    -- 00:30～24:00
  PRIMARY KEY (poll_date_id),
  UNIQUE KEY uk_poll_date (poll_id, candidate_date),
  CONSTRAINT fk_poll_date_poll FOREIGN KEY (poll_id) REFERENCES time_poll (poll_id),
  CONSTRAINT chk_poll_date_range CHECK (range_start < range_end)
) ENGINE = InnoDB COMMENT = '調查候選日期';

CREATE TABLE poll_slot (
  slot_id      VARCHAR(36) NOT NULL,
  poll_date_id VARCHAR(36) NOT NULL,
  slot_start   DATETIME    NOT NULL,
  slot_end     DATETIME    NOT NULL,                      -- 每格 30 分鐘
  PRIMARY KEY (slot_id),
  UNIQUE KEY uk_poll_slot (poll_date_id, slot_start),
  CONSTRAINT fk_poll_slot_date FOREIGN KEY (poll_date_id) REFERENCES poll_date (poll_date_id),
  CONSTRAINT chk_poll_slot_30min CHECK (slot_end = slot_start + INTERVAL 30 MINUTE)
) ENGINE = InnoDB COMMENT = '調查時段格';

CREATE TABLE poll_response (
  response_id  VARCHAR(36) NOT NULL,
  poll_id      VARCHAR(36) NOT NULL,
  user_id      VARCHAR(36) NOT NULL,
  submitted_at DATETIME    NOT NULL,
  updated_at   DATETIME    NOT NULL,
  PRIMARY KEY (response_id),
  UNIQUE KEY uk_poll_response (poll_id, user_id),         -- 一人一調查一份回覆
  KEY idx_poll_response_user (user_id),
  CONSTRAINT fk_poll_response_poll FOREIGN KEY (poll_id) REFERENCES time_poll (poll_id),
  CONSTRAINT fk_poll_response_user FOREIGN KEY (user_id) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '調查回覆';

-- 回覆與時段須屬同一調查，由後端檢查（約束 11）
CREATE TABLE availability (
  response_id VARCHAR(36) NOT NULL,
  slot_id     VARCHAR(36) NOT NULL,
  PRIMARY KEY (response_id, slot_id),
  KEY idx_availability_slot (slot_id),
  CONSTRAINT fk_availability_response FOREIGN KEY (response_id) REFERENCES poll_response (response_id),
  CONSTRAINT fk_availability_slot FOREIGN KEY (slot_id) REFERENCES poll_slot (slot_id)
) ENGINE = InnoDB COMMENT = '回覆選取的可行時段';

CREATE TABLE poll_invitation (
  invitation_id VARCHAR(36)  NOT NULL,
  poll_id       VARCHAR(36)  NOT NULL,
  invitee_id    VARCHAR(36)  NOT NULL,
  issued_by     VARCHAR(36)  NOT NULL,
  token_hash    VARCHAR(255) NOT NULL,
  status        VARCHAR(20)  NOT NULL,                    -- 發出／接受／拒絕／撤銷，代碼待定
  PRIMARY KEY (invitation_id),
  UNIQUE KEY uk_poll_invitation_token (token_hash),
  KEY idx_poll_invitation_poll (poll_id),
  KEY idx_poll_invitation_invitee (invitee_id),
  KEY idx_poll_invitation_issuer (issued_by),
  CONSTRAINT fk_poll_invitation_poll FOREIGN KEY (poll_id) REFERENCES time_poll (poll_id),
  CONSTRAINT fk_poll_invitation_invitee FOREIGN KEY (invitee_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_poll_invitation_issuer FOREIGN KEY (issued_by) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '調查指定名單邀請';


-- =====================================================================
-- （1）活動與主辦團隊
-- =====================================================================

-- 草稿只要求名稱（G09），所以活動設定與時間欄位允許為空，發布時由後端檢查必填
CREATE TABLE event (
  event_id                     VARCHAR(36)  NOT NULL,
  created_by                   VARCHAR(36)  NOT NULL,     -- 原始主辦人
  owner_id                     VARCHAR(36)  NOT NULL,     -- 現任 Owner
  source_event_id              VARCHAR(36)  NULL,         -- 再辦一次的來源活動
  source_poll_id               VARCHAR(36)  NULL,         -- 由調查建立的來源
  title                        VARCHAR(100) NOT NULL,     -- 資料字典補充；F09：1～100 字，草稿也必填
  description                  VARCHAR(5000) NULL,        -- 資料字典補充；F09：發布必填，1～5,000 字
  region                       VARCHAR(10)  NULL,         -- 資料字典補充；F09：發布必填，G05 縣市
  location                     VARCHAR(200) NULL,         -- 資料字典補充；F09：發布必填，1～200 字
  event_type                   VARCHAR(20)  NULL,
  visibility                   VARCHAR(20)  NULL,
  approval_mode                VARCHAR(10)  NULL,
  status                       VARCHAR(20)  NOT NULL DEFAULT 'DRAFT',
  capacity                     INT          NULL,         -- Invitation-only 不適用
  registration_start_at        DATETIME     NULL,
  registration_end_at          DATETIME     NULL,
  start_at                     DATETIME     NULL,
  end_at                       DATETIME     NULL,
  published_at                 DATETIME     NULL,
  registration_closed_early_at DATETIME     NULL,
  takedown_reason              VARCHAR(500) NULL,
  taken_down_at                DATETIME     NULL,         -- 實體表補充；下架時間
  cancel_reason                VARCHAR(500) NULL,         -- 實體表補充；取消原因
  cancelled_at                 DATETIME     NULL,         -- 實體表補充；取消時間
  deleted_at                   DATETIME     NULL,         -- 實體表補充；刪除標記（軟刪除，有值表示已刪）
  version                      INT          NOT NULL DEFAULT 1, -- 編輯版本；每次儲存活動 +1，避免主辦團隊同時編輯互相覆蓋
  PRIMARY KEY (event_id),
  KEY idx_event_created_by (created_by),
  KEY idx_event_owner (owner_id),
  KEY idx_event_source_event (source_event_id),
  KEY idx_event_source_poll (source_poll_id),
  KEY idx_event_status_start (status, start_at),
  CONSTRAINT fk_event_created_by FOREIGN KEY (created_by) REFERENCES `user` (user_id),
  CONSTRAINT fk_event_owner FOREIGN KEY (owner_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_event_source_event FOREIGN KEY (source_event_id) REFERENCES event (event_id),
  CONSTRAINT fk_event_source_poll FOREIGN KEY (source_poll_id) REFERENCES time_poll (poll_id),
  CONSTRAINT chk_event_title_nonblank CHECK (title REGEXP '[^[:space:]]'),
  CONSTRAINT chk_event_not_self_source CHECK (source_event_id <> event_id),
  CONSTRAINT chk_event_region CHECK (region IN (
    '臺北市', '新北市', '桃園市', '臺中市', '臺南市', '高雄市', '基隆市', '新竹市',
    '嘉義市', '新竹縣', '苗栗縣', '彰化縣', '南投縣', '雲林縣', '嘉義縣', '屏東縣',
    '宜蘭縣', '花蓮縣', '臺東縣', '澎湖縣', '金門縣', '連江縣', '其他地區')),
  CONSTRAINT chk_event_type CHECK (event_type IN ('FORMAL', 'SOCIAL')),
  CONSTRAINT chk_event_visibility CHECK (visibility IN ('PUBLIC', 'PRIVATE_ROOM', 'INVITATION_ONLY')),
  CONSTRAINT chk_event_approval_mode CHECK (approval_mode IN ('AUTO', 'MANUAL')),
  CONSTRAINT chk_event_status CHECK (status IN (
    'DRAFT', 'SCHEDULED', 'OPEN', 'CLOSED', 'CHECKIN_OPEN',
    'ONGOING', 'ENDED', 'CANCELLED', 'TAKEN_DOWN')),
  CONSTRAINT chk_event_capacity CHECK (capacity BETWEEN 1 AND 9999),
  CONSTRAINT chk_event_time CHECK (end_at > start_at),
  CONSTRAINT chk_event_registration_time CHECK (
    registration_start_at < registration_end_at
    AND registration_end_at <= start_at - INTERVAL 90 MINUTE)
) ENGINE = InnoDB COMMENT = '活動';

-- 只記共同主辦；removed_at 為空表示在任，每場最多 4 位由後端檢查（約束 2）
CREATE TABLE event_organizer (
  organizer_id VARCHAR(36) NOT NULL,
  event_id     VARCHAR(36) NOT NULL,
  user_id      VARCHAR(36) NOT NULL,
  assigned_by  VARCHAR(36) NOT NULL,
  assigned_at  DATETIME    NOT NULL,
  removed_at   DATETIME    NULL,
  PRIMARY KEY (organizer_id),
  KEY idx_event_organizer_event (event_id),
  KEY idx_event_organizer_user (user_id),
  KEY idx_event_organizer_assigner (assigned_by),
  CONSTRAINT fk_event_organizer_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_event_organizer_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_event_organizer_assigner FOREIGN KEY (assigned_by) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '共同主辦';

CREATE TABLE ownership_nomination (
  nomination_id  VARCHAR(36)   NOT NULL,
  event_id       VARCHAR(36)   NOT NULL,
  event_title    VARCHAR(100)  NOT NULL,
  current_owner  VARCHAR(36)   NOT NULL,
  candidate_id   VARCHAR(36)   NOT NULL,
  admin_id       VARCHAR(36)   NOT NULL,
  basis          VARCHAR(24)   NOT NULL,
  reason         VARCHAR(1000) NOT NULL,
  requires_cohost BOOLEAN      NOT NULL,
  status         VARCHAR(16)   NOT NULL,
  created_at     DATETIME      NOT NULL,
  responded_at   DATETIME      NULL,
  PRIMARY KEY (nomination_id),
  KEY idx_ownership_nomination_event (event_id, current_owner, status),
  KEY idx_ownership_nomination_candidate (candidate_id, created_at),
  CONSTRAINT fk_ownership_nomination_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_ownership_nomination_owner FOREIGN KEY (current_owner) REFERENCES `user` (user_id),
  CONSTRAINT fk_ownership_nomination_candidate FOREIGN KEY (candidate_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_ownership_nomination_admin FOREIGN KEY (admin_id) REFERENCES `user` (user_id),
  CONSTRAINT chk_ownership_nomination_not_owner CHECK (candidate_id <> current_owner),
  CONSTRAINT chk_ownership_nomination_basis CHECK (basis IN ('OWNER_SUSPENDED', 'OWNER_CONSENT', 'OTHER_VERIFIABLE')),
  CONSTRAINT chk_ownership_nomination_status CHECK (status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'TRANSFERRED', 'SUPERSEDED')),
  CONSTRAINT chk_ownership_nomination_response CHECK (
    status = 'SUPERSEDED'
    OR (status = 'PENDING' AND responded_at IS NULL)
    OR (status IN ('ACCEPTED', 'DECLINED', 'TRANSFERRED') AND responded_at IS NOT NULL))
) ENGINE = InnoDB COMMENT = 'Owner 接任提名及回覆';

CREATE TABLE ownership_transfer (
  transfer_id    VARCHAR(36) NOT NULL,
  event_id       VARCHAR(36) NOT NULL,
  from_owner     VARCHAR(36) NOT NULL,
  to_owner       VARCHAR(36) NOT NULL,
  admin_id       VARCHAR(36) NOT NULL,
  transferred_at DATETIME    NOT NULL,
  outcome        VARCHAR(20) NOT NULL,                    -- 資料字典補充；移轉與復開的結果，代碼待定
  PRIMARY KEY (transfer_id),
  KEY idx_ownership_transfer_event (event_id),
  KEY idx_ownership_transfer_from (from_owner),
  KEY idx_ownership_transfer_to (to_owner),
  KEY idx_ownership_transfer_admin (admin_id),
  CONSTRAINT fk_ownership_transfer_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_ownership_transfer_from FOREIGN KEY (from_owner) REFERENCES `user` (user_id),
  CONSTRAINT fk_ownership_transfer_to FOREIGN KEY (to_owner) REFERENCES `user` (user_id),
  CONSTRAINT fk_ownership_transfer_admin FOREIGN KEY (admin_id) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = 'Owner 移轉紀錄';


-- =====================================================================
-- （2）活動分類與私人存取
-- =====================================================================

CREATE TABLE category (
  category_id VARCHAR(36) NOT NULL,
  name        VARCHAR(30) NOT NULL,                       -- F25：1～30 字，不得重名
  is_active   BOOLEAN     NOT NULL DEFAULT TRUE,
  PRIMARY KEY (category_id),
  UNIQUE KEY uk_category_name (name)
) ENGINE = InnoDB COMMENT = '活動分類';

-- 每場 1～3 個分類由後端檢查（約束 4）
CREATE TABLE event_category (
  event_id    VARCHAR(36) NOT NULL,
  category_id VARCHAR(36) NOT NULL,
  PRIMARY KEY (event_id, category_id),
  KEY idx_event_category_category (category_id),
  CONSTRAINT fk_event_category_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_event_category_category FOREIGN KEY (category_id) REFERENCES category (category_id)
) ENGINE = InnoDB COMMENT = '活動與分類關聯';

-- 六位數字房間碼，活動與調查共用且永不回收（G07、約束 5）
CREATE TABLE room_code (
  code        CHAR(6)     NOT NULL,
  event_id    VARCHAR(36) NULL,
  poll_id     VARCHAR(36) NULL,
  assigned_at DATETIME    NOT NULL,
  retired_at  DATETIME    NULL,
  PRIMARY KEY (code),
  KEY idx_room_code_event (event_id),
  KEY idx_room_code_poll (poll_id),
  CONSTRAINT fk_room_code_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_room_code_poll FOREIGN KEY (poll_id) REFERENCES time_poll (poll_id),
  CONSTRAINT chk_room_code_format CHECK (code REGEXP '^[0-9]{6}$'),
  CONSTRAINT chk_room_code_one_target CHECK ((event_id IS NULL) <> (poll_id IS NULL))
) ENGINE = InnoDB COMMENT = '私人房間碼';

CREATE TABLE room_access (
  access_id   VARCHAR(36) NOT NULL,
  user_id     VARCHAR(36) NOT NULL,
  code        CHAR(6)     NOT NULL,
  verified_at DATETIME    NOT NULL,
  PRIMARY KEY (access_id),
  KEY idx_room_access_user (user_id),
  KEY idx_room_access_code (code),
  CONSTRAINT fk_room_access_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_room_access_code FOREIGN KEY (code) REFERENCES room_code (code)
) ENGINE = InnoDB COMMENT = '房間碼驗證紀錄';


-- =====================================================================
-- （3）報名、取消與邀請
-- =====================================================================

CREATE TABLE invitation (
  invitation_id VARCHAR(36)  NOT NULL,
  event_id      VARCHAR(36)  NOT NULL,
  invitee_id    VARCHAR(36)  NOT NULL,
  issued_by     VARCHAR(36)  NOT NULL,
  token_hash    VARCHAR(255) NOT NULL,
  status        VARCHAR(20)  NOT NULL,                    -- 發出／接受／拒絕／撤銷，代碼待定
  issued_at     DATETIME     NOT NULL,                    -- 實體表補充；發出時間
  responded_at  DATETIME     NULL,                        -- 實體表補充；接受或拒絕時間
  revoked_at    DATETIME     NULL,                        -- 實體表補充；撤銷時間
  PRIMARY KEY (invitation_id),
  UNIQUE KEY uk_invitation_token (token_hash),
  KEY idx_invitation_event (event_id),
  KEY idx_invitation_invitee (invitee_id),
  KEY idx_invitation_issuer (issued_by),
  CONSTRAINT fk_invitation_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_invitation_invitee FOREIGN KEY (invitee_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_invitation_issuer FOREIGN KEY (issued_by) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '活動指定名單邀請';

-- 同會員同活動可有多筆歷史，故不對 (event_id, user_id) 設唯一（約束 6）；
-- 「不得重複有效報名」由後端檢查
CREATE TABLE registration (
  registration_id VARCHAR(36) NOT NULL,
  event_id        VARCHAR(36) NOT NULL,
  user_id         VARCHAR(36) NOT NULL,
  invitation_id   VARCHAR(36) NULL,
  reviewed_by     VARCHAR(36) NULL,                       -- 系統自動處理時為空
  status          VARCHAR(20) NOT NULL,
  registered_at   DATETIME    NOT NULL,                   -- 原始報名時間，不被審核時間取代
  reviewed_at     DATETIME    NULL,                       -- 實體表補充；審核時間
  closed_at       DATETIME    NULL,
  reason          VARCHAR(500) NULL,                      -- 資料字典補充；F14：拒絕必填 1～500 字，核准選填
  closed_result   VARCHAR(30) NULL,                       -- 資料字典補充；FR-076 終態碼待定
  PRIMARY KEY (registration_id),
  KEY idx_registration_event_status (event_id, status),
  KEY idx_registration_user (user_id),
  KEY idx_registration_invitation (invitation_id),
  KEY idx_registration_reviewer (reviewed_by),
  CONSTRAINT fk_registration_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_registration_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_registration_invitation FOREIGN KEY (invitation_id) REFERENCES invitation (invitation_id),
  CONSTRAINT fk_registration_reviewer FOREIGN KEY (reviewed_by) REFERENCES `user` (user_id),
  CONSTRAINT chk_registration_status CHECK (status IN (
    'PENDING', 'WAITLISTED', 'APPROVED', 'REJECTED', 'CANCELLED'))
) ENGINE = InnoDB COMMENT = '報名';

-- 每筆報名至多一筆取消申請（約束 8）
CREATE TABLE cancellation_request (
  request_id      VARCHAR(36) NOT NULL,
  registration_id VARCHAR(36) NOT NULL,
  resolved_by     VARCHAR(36) NULL,                       -- 逾時自動核准時為空
  status          VARCHAR(20) NOT NULL,                   -- PENDING／APPROVED／REJECTED／AUTO_APPROVED／CLOSED
  requested_at    DATETIME    NOT NULL,
  deadline_at     DATETIME    NOT NULL,
  resolved_at     DATETIME    NULL,
  request_reason  VARCHAR(500) NULL,                      -- F15：人工申請原因 1～500 字
  review_note     VARCHAR(500) NULL,                      -- F15：審核說明，拒絕必填、核准選填
  PRIMARY KEY (request_id),
  UNIQUE KEY uk_cancellation_request_registration (registration_id),
  KEY idx_cancellation_request_resolver (resolved_by),
  CONSTRAINT fk_cancellation_request_registration FOREIGN KEY (registration_id) REFERENCES registration (registration_id),
  CONSTRAINT fk_cancellation_request_resolver FOREIGN KEY (resolved_by) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '取消報名申請';

CREATE TABLE waitlist_offer (
  offer_id        VARCHAR(36) NOT NULL,
  event_id        VARCHAR(36) NOT NULL,
  invitee_id      VARCHAR(36) NOT NULL,
  registration_id VARCHAR(36) NULL,                       -- 人工加入在接受前可為空
  issued_by       VARCHAR(36) NULL,                       -- 自動遞補時為空
  offer_type      VARCHAR(20) NOT NULL,
  status          VARCHAR(20) NOT NULL,                   -- 有效／接受／拒絕／到期，代碼待定
  issued_at       DATETIME    NOT NULL,                   -- 資料字典補充；到期時間由發出時間計算
  expires_at      DATETIME    NOT NULL,
  resolved_at     DATETIME    NULL,                       -- 資料字典補充；接受、拒絕或到期結案時間
  PRIMARY KEY (offer_id),
  KEY idx_waitlist_offer_event (event_id),
  KEY idx_waitlist_offer_invitee (invitee_id),
  KEY idx_waitlist_offer_registration (registration_id),
  KEY idx_waitlist_offer_issuer (issued_by),
  CONSTRAINT fk_waitlist_offer_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_waitlist_offer_invitee FOREIGN KEY (invitee_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_waitlist_offer_registration FOREIGN KEY (registration_id) REFERENCES registration (registration_id),
  CONSTRAINT fk_waitlist_offer_issuer FOREIGN KEY (issued_by) REFERENCES `user` (user_id),
  CONSTRAINT chk_waitlist_offer_type CHECK (offer_type IN ('WAITLIST', 'MANUAL_JOIN'))
) ENGINE = InnoDB COMMENT = '候補遞補／人工加入邀請';


-- =====================================================================
-- （5）簽到、收藏與評論
-- =====================================================================

-- 每筆報名至多一筆簽到（約束 10）
CREATE TABLE check_in (
  checkin_id      VARCHAR(36) NOT NULL,
  registration_id VARCHAR(36) NOT NULL,
  operator_id     VARCHAR(36) NOT NULL,
  method          VARCHAR(10) NOT NULL,
  checked_at      DATETIME    NOT NULL,
  PRIMARY KEY (checkin_id),
  UNIQUE KEY uk_check_in_registration (registration_id),
  KEY idx_check_in_operator (operator_id),
  CONSTRAINT fk_check_in_registration FOREIGN KEY (registration_id) REFERENCES registration (registration_id),
  CONSTRAINT fk_check_in_operator FOREIGN KEY (operator_id) REFERENCES `user` (user_id),
  CONSTRAINT chk_check_in_method CHECK (method IN ('SELF', 'MANUAL'))
) ENGINE = InnoDB COMMENT = '簽到';

CREATE TABLE favorite (
  user_id    VARCHAR(36) NOT NULL,
  event_id   VARCHAR(36) NOT NULL,
  created_at DATETIME    NOT NULL,
  PRIMARY KEY (user_id, event_id),
  KEY idx_favorite_event (event_id),
  CONSTRAINT fk_favorite_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_favorite_event FOREIGN KEY (event_id) REFERENCES event (event_id)
) ENGINE = InnoDB COMMENT = '收藏';

-- 自刪後可重發，所以不對 (event_id, author_id) 設唯一；「每人每場一篇有效貼文」由後端檢查
CREATE TABLE review (
  review_id     VARCHAR(36) NOT NULL,
  event_id      VARCHAR(36) NOT NULL,
  author_id     VARCHAR(36) NOT NULL,
  checkin_id    VARCHAR(36) NOT NULL,
  deleted_by    VARCHAR(36) NULL,
  rating        TINYINT     NOT NULL,
  `text`        VARCHAR(300) NOT NULL DEFAULT '',         -- 資料字典補充；F21：選填，0～300 字，空白存空字串
  delete_source VARCHAR(10) NOT NULL,                     -- 未刪除／本人刪除／Admin 刪除，代碼待定
  created_at    DATETIME    NOT NULL,                     -- 實體表補充；建立時間
  updated_at    DATETIME    NULL,                         -- 實體表補充；最後修改時間
  deleted_at    DATETIME    NULL,
  delete_reason VARCHAR(1000) NULL,                       -- 實體表補充；Admin 刪除原因（F24：1～1,000 字）
  PRIMARY KEY (review_id),
  KEY idx_review_event (event_id),
  KEY idx_review_author (author_id),
  KEY idx_review_checkin (checkin_id),
  KEY idx_review_deleted_by (deleted_by),
  CONSTRAINT fk_review_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_review_author FOREIGN KEY (author_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_review_checkin FOREIGN KEY (checkin_id) REFERENCES check_in (checkin_id),
  CONSTRAINT fk_review_deleted_by FOREIGN KEY (deleted_by) REFERENCES `user` (user_id),
  CONSTRAINT chk_review_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE = InnoDB COMMENT = '活動評價';


-- =====================================================================
-- （6）通知、治理與稽核
-- =====================================================================

CREATE TABLE announcement (
  announcement_id VARCHAR(36)   NOT NULL,
  event_id        VARCHAR(36)   NOT NULL,
  sender_id       VARCHAR(36)   NOT NULL,
  title           VARCHAR(100)  NOT NULL,                 -- F22：1～100 字
  body            VARCHAR(2000) NOT NULL,                 -- F22：1～2,000 字
  published_at    DATETIME      NOT NULL,
  PRIMARY KEY (announcement_id),
  KEY idx_announcement_event (event_id),
  KEY idx_announcement_sender (sender_id),
  CONSTRAINT fk_announcement_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_announcement_sender FOREIGN KEY (sender_id) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '活動公告';

-- 同一事件同一收件人只有一則通知（約束 13）
CREATE TABLE notification (
  notification_id  VARCHAR(36)  NOT NULL,
  user_id          VARCHAR(36)  NOT NULL,
  event_id         VARCHAR(36)  NULL,                     -- 帳號通知時為空
  announcement_id  VARCHAR(36)  NULL,                     -- 系統通知時為空
  source_event_key VARCHAR(128) NOT NULL,
  title            VARCHAR(100) NOT NULL,                 -- 實體表補充；通知標題
  body             VARCHAR(2000) NOT NULL,                -- 實體表補充；依收件人資格裁切後的內容
  created_at       DATETIME     NOT NULL,
  read_at          DATETIME     NULL,
  PRIMARY KEY (notification_id),
  UNIQUE KEY uk_notification_source (source_event_key, user_id),
  KEY idx_notification_user_created (user_id, created_at),
  KEY idx_notification_event (event_id),
  KEY idx_notification_announcement (announcement_id),
  CONSTRAINT fk_notification_user FOREIGN KEY (user_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_notification_event FOREIGN KEY (event_id) REFERENCES event (event_id),
  CONSTRAINT fk_notification_announcement FOREIGN KEY (announcement_id) REFERENCES announcement (announcement_id)
) ENGINE = InnoDB COMMENT = '站內通知';

CREATE TABLE report_reason (
  reason_id         VARCHAR(36) NOT NULL,
  title             VARCHAR(30) NOT NULL,                 -- F25：1～30 字，不得重名
  applies_to_event  BOOLEAN     NOT NULL DEFAULT TRUE,    -- 資料字典補充；F25：適用目標至少選 1 種
  applies_to_review BOOLEAN     NOT NULL DEFAULT TRUE,    -- 資料字典補充
  is_active         BOOLEAN     NOT NULL DEFAULT TRUE,
  PRIMARY KEY (reason_id),
  UNIQUE KEY uk_report_reason_title (title),
  CONSTRAINT chk_report_reason_target CHECK (applies_to_event OR applies_to_review)
) ENGINE = InnoDB COMMENT = '檢舉原因';

-- 檢舉目標必須恰好是活動或評論其中之一（約束 14）
CREATE TABLE report (
  report_id        VARCHAR(36) NOT NULL,
  reporter_id      VARCHAR(36) NOT NULL,
  reason_id        VARCHAR(36) NOT NULL,
  target_event_id  VARCHAR(36) NULL,
  target_review_id VARCHAR(36) NULL,
  handled_by       VARCHAR(36) NULL,
  explanation      VARCHAR(1000) NOT NULL,                -- 資料字典補充；F23：必填，1～1,000 字
  status           VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  result           VARCHAR(20) NULL,                      -- 資料字典補充；F24：結案時必填
  created_at       DATETIME    NOT NULL,                  -- 實體表補充；提出時間
  handled_at       DATETIME    NULL,                      -- 實體表補充；最近處理時間
  handling_note    VARCHAR(1000) NULL,
  PRIMARY KEY (report_id),
  KEY idx_report_reporter (reporter_id),
  KEY idx_report_reason (reason_id),
  KEY idx_report_target_event (target_event_id),
  KEY idx_report_target_review (target_review_id),
  KEY idx_report_handler (handled_by),
  KEY idx_report_status (status),
  CONSTRAINT fk_report_reporter FOREIGN KEY (reporter_id) REFERENCES `user` (user_id),
  CONSTRAINT fk_report_reason FOREIGN KEY (reason_id) REFERENCES report_reason (reason_id),
  CONSTRAINT fk_report_target_event FOREIGN KEY (target_event_id) REFERENCES event (event_id),
  CONSTRAINT fk_report_target_review FOREIGN KEY (target_review_id) REFERENCES review (review_id),
  CONSTRAINT fk_report_handler FOREIGN KEY (handled_by) REFERENCES `user` (user_id),
  CONSTRAINT chk_report_explanation_nonblank CHECK (explanation REGEXP '[^[:space:]]'),
  CONSTRAINT chk_report_one_target CHECK ((target_event_id IS NULL) <> (target_review_id IS NULL)),
  CONSTRAINT chk_report_status CHECK (status IN ('PENDING', 'IN_PROGRESS', 'CLOSED')),
  CONSTRAINT chk_report_result CHECK (result IN ('SUBSTANTIATED', 'UNSUBSTANTIATED')),
  CONSTRAINT chk_report_closed_has_result CHECK (status <> 'CLOSED' OR result IS NOT NULL)
) ENGINE = InnoDB COMMENT = '檢舉';

-- target_id 只是邏輯參照，不設外鍵
CREATE TABLE audit_log (
  log_id      VARCHAR(36)  NOT NULL,
  actor_id    VARCHAR(36)  NULL,                          -- 系統動作時為空
  target_type VARCHAR(30)  NOT NULL,
  target_id   VARCHAR(128) NOT NULL,
  action      VARCHAR(50)  NOT NULL,
  occurred_at DATETIME     NOT NULL,
  outcome     VARCHAR(20)  NOT NULL,                      -- 資料字典補充；動作結果，代碼待定
  before_state JSON        NULL,                          -- 實體表補充；必要的前狀態，不含敏感個資或憑證
  after_state  JSON        NULL,                          -- 實體表補充；必要的後狀態
  summary      VARCHAR(500) NULL,                         -- 實體表補充；經過濾的摘要
  PRIMARY KEY (log_id),
  KEY idx_audit_log_actor (actor_id),
  KEY idx_audit_log_target (target_type, target_id),
  KEY idx_audit_log_occurred (occurred_at),
  CONSTRAINT fk_audit_log_actor FOREIGN KEY (actor_id) REFERENCES `user` (user_id)
) ENGINE = InnoDB COMMENT = '稽核紀錄';


-- =====================================================================
-- 初始選項（FORM-1.0 課程版初始清單）
-- =====================================================================

INSERT INTO category (category_id, name) VALUES
  ('CAT-001', '工作坊'),
  ('CAT-002', '講座'),
  ('CAT-003', '課程'),
  ('CAT-004', '桌遊'),
  ('CAT-005', '運動'),
  ('CAT-006', '戶外'),
  ('CAT-007', '聚會'),
  ('CAT-008', '讀書會'),
  ('CAT-009', '其他');

INSERT INTO report_reason (reason_id, title, applies_to_event, applies_to_review) VALUES
  ('RR-001', '垃圾訊息／廣告', TRUE, TRUE),
  ('RR-002', '不實或誤導資訊', TRUE, TRUE),
  ('RR-003', '騷擾或歧視',     TRUE, TRUE),
  ('RR-004', '不當內容',       TRUE, TRUE),
  ('RR-005', '活動資訊有誤',   TRUE, FALSE),
  ('RR-006', '其他',           TRUE, TRUE);
