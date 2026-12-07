// The application always uses the Python API. The old local adapter is test-only.
export function createRepository() {
  async function request(
    path,
    body,
    method = body === undefined ? "GET" : "POST",
  ) {
    let response;
    try {
      response = await fetch(`/api${path}`, {
        method,
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-JoinPal-Request": "1",
        },
        ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
        signal: AbortSignal.timeout(10000),
      });
    } catch {
      throw new Error("無法連線到伺服器，請確認後端服務已啟動後重試。");
    }
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error("伺服器暫時沒有回應，請確認後端服務後重試。");
    }
    if (!response.ok) {
      const error = new Error(data.message || "操作未完成，請稍後重試。");
      error.fields = data.fields || {};
      error.status = response.status;
      throw error;
    }
    return data;
  }
  return {
    snapshot: () => request("/state"),
    options: () => request("/options"),
    submitReport: (values) => request("/reports", values),
    reports: () => request("/admin/reports"),
    adminEvents: () => request("/admin/events"),
    adminMembers: () => request("/admin/members"),
    adminAudit: () => request("/admin/audit"),
    nominateOwner: (id, values) => request(`/admin/events/${encodeURIComponent(id)}/nominations`, values),
    transferOwner: (id, nominationId) => request(`/admin/events/${encodeURIComponent(id)}/transfer`, { nominationId, confirmed: true }),
    ownershipNominations: () => request("/ownership-nominations"),
    respondOwnershipNomination: (id, accept) => request(`/ownership-nominations/${encodeURIComponent(id)}/respond`, { accept }),
    handleReport: (id, values) => request(`/admin/reports/${encodeURIComponent(id)}`, values, "PATCH"),
    removeReview: (id, values) => request(`/admin/reviews/${encodeURIComponent(id)}/remove`, values),
    saveOption: (kind, id, values) => request(`/admin/options/${kind}${id ? `/${encodeURIComponent(id)}` : ""}`, values, id ? "PATCH" : "POST"),
    reopenEvent: (id, values) => request(`/admin/events/${encodeURIComponent(id)}/reopen`, values),
    setFavorite: (id, saved) => request(`/events/${encodeURIComponent(id)}/favorite`, {}, saved ? "PUT" : "DELETE"),
    announcements: (id) => request(`/events/${encodeURIComponent(id)}/announcements`),
    previewAnnouncement: (id, values) => request(`/events/${encodeURIComponent(id)}/announcements/preview`, values),
    sendAnnouncement: (id, values) => request(`/events/${encodeURIComponent(id)}/announcements`, { ...values, confirmed: true }),
    cohosts: (id) => request(`/events/${encodeURIComponent(id)}/cohosts`),
    previewCohost: (id, reference) => request(`/events/${encodeURIComponent(id)}/cohosts/preview`, { reference }),
    appointCohost: (id, userId) => request(`/events/${encodeURIComponent(id)}/cohosts`, { userId, confirmed: true }),
    removeCohost: (id, userId) => request(`/events/${encodeURIComponent(id)}/cohosts/${encodeURIComponent(userId)}/remove`, { confirmed: true }),
    register: (values) => request("/auth/register", values),
    login: (email, password) => request("/auth/login", { email, password }),
    logout: () => request("/auth/logout", {}),
    requestMail: (email, purpose) =>
      request(
        purpose === "VERIFY"
          ? "/auth/verification-email"
          : "/auth/password-email",
        { email },
      ),
    verify: async (token) => {
      // Finish clearing this browser's cookie before consuming the token. The
      // later verify response must never erase a newer login from another tab.
      await request("/auth/logout", {});
      try { localStorage.setItem("joinpal-auth-change", `${Date.now()}:${Math.random()}`); } catch { /* Storage may be unavailable. */ }
      return request("/auth/verify", { token });
    },
    profile: (id) => request(`/profiles/${encodeURIComponent(id)}`),
    updateProfile: (values) => request("/profile", values, "PATCH"),
    updateName: (name) => request("/account/name", { name }, "PATCH"),
    changeEmail: (email, password) => request("/account/email-change", { email, password }),
    resetPassword: (token, password, confirmPassword) =>
      request("/auth/reset-password", { token, password, confirmPassword }),
    saveEvent: async (values, id, publish) => {
      // Send only editable form fields, never computed totals or owner identifiers.
      const fields = [
        "title",
        "description",
        "location",
        "region",
        "type",
        "approvalMode",
        "categories",
        "capacity",
        "startAt",
        "endAt",
        "regStartAt",
        "regEndAt",
        "visibility",
      ];
      const payload = Object.fromEntries(fields.map((k) => [k, values[k]]));
      payload.roomCode =
        values.visibility === "PRIVATE_ROOM" ? values.roomCode : "";
      if (values.visibility === "INVITATION_ONLY") payload.capacity = "";
      // { id, roomCodeTaken }: a draft still saves when its room code is taken.
      // An edit carries the version the editor loaded, so a stale copy cannot overwrite another host's save.
      return request(
        id ? `/events/${encodeURIComponent(id)}` : "/events",
        id ? { values: payload, publish, version: values.version ?? null } : { values: payload, publish },
        id ? "PUT" : "POST",
      );
    },
    checkRoomCode: (code, eventId) =>
      request("/room-codes/check", { code: code.trim(), eventId: eventId || null }),
    verifyRoom: (code) => request("/rooms/verify", { code }),
    polls: () => request("/polls"),
    poll: (id) => request(`/polls/${encodeURIComponent(id)}`),
    createPoll: (values) => request("/polls", values),
    editPoll: (id, values) => request(`/polls/${encodeURIComponent(id)}`, values, "PATCH"),
    previewPollInvitee: (reference) => request("/polls/invitees/preview", { reference }),
    replyPoll: (id, slotIds) => request(`/polls/${encodeURIComponent(id)}/reply`, { slotIds, confirmed: true }, "PUT"),
    respondPollInvitation: (id, action) => request(`/poll-invitations/${encodeURIComponent(id)}/${action}`, {}),
    convertPoll: (id, slotIds) => request(`/polls/${encodeURIComponent(id)}/convert`, { slotIds }),
    changeRoomCode: (id, code) =>
      request(`/events/${encodeURIComponent(id)}/room-code`, { code }),
    previewInvitee: (id, reference) => request(`/events/${encodeURIComponent(id)}/invitations/preview`, { reference }),
    invite: (id, userId) => request(`/events/${encodeURIComponent(id)}/invitations`, { userId }),
    notifications: () => request("/notifications"),
    lookupGovernanceEvent: (reference) => request("/admin/events/lookup", { reference }),
    memberGovernance: (id) => request(`/admin/members/${encodeURIComponent(id)}/governance`),
    governMember: (id, action, values) => request(`/admin/members/${encodeURIComponent(id)}/${action}`, values),
    takeDownEvent: (id, values) => request(`/admin/events/${encodeURIComponent(id)}/takedown`, values),
    lookupMember: (reference) => request("/admin/members/lookup", { reference }),
    correctMember: (id, values) => request(`/admin/members/${encodeURIComponent(id)}`, values, "PATCH"),
    respondInvitation: (id, action) =>
      request(`/invitations/${encodeURIComponent(id)}/${action}`, {}),
    revokeInvitation: (id) =>
      request(`/invitations/${encodeURIComponent(id)}/revoke`, {}),
    checkIn: (id) => request(`/events/${encodeURIComponent(id)}/check-in`, {}),
    manualCheckIn: (id) =>
      request(`/registrations/${encodeURIComponent(id)}/check-in`, {}),
    board: () => request("/board"),
    createShare: (id, values) =>
      request(`/events/${encodeURIComponent(id)}/reviews`, values),
    updateShare: (id, values) =>
      request(`/reviews/${encodeURIComponent(id)}`, values, "PUT"),
    deleteShare: (id) =>
      request(`/reviews/${encodeURIComponent(id)}/delete`, {}),
    deleteDraft: (id) =>
      request(`/events/${encodeURIComponent(id)}/delete-draft`, { confirmed: true }),
    cancelEvent: (id, reason) =>
      request(`/events/${encodeURIComponent(id)}/cancel`, { reason, confirmed: true }),
    closeRegistration: (id) =>
      request(`/events/${encodeURIComponent(id)}/close-registration`, { confirmed: true }),
    cancelRegistration: (id, reason = "") =>
      request(`/registrations/${encodeURIComponent(id)}/cancel`, {
        confirmed: true,
        reason,
      }),
    reviewCancelRequest: (id, decision, note = "") =>
      request(`/cancellation-requests/${encodeURIComponent(id)}/review`, {
        decision,
        note,
      }),
    previewOfferMember: (id, reference) =>
      request(`/events/${encodeURIComponent(id)}/offers/preview`, {
        reference,
      }),
    manualOffer: (id, target) =>
      request(`/events/${encodeURIComponent(id)}/offers`, target),
    respondOffer: (id, action) =>
      request(`/offers/${encodeURIComponent(id)}/${action}`, {}),
    repeatEvent: async (id) =>
      (await request(`/events/${encodeURIComponent(id)}/repeat`, {})).id,
    apply: (id) =>
      request(`/events/${encodeURIComponent(id)}/registrations`, {}),
    review: (id, decision, reason) =>
      request(`/registrations/${encodeURIComponent(id)}/review`, {
        decision,
        reason,
      }),
    markRead: (id) =>
      request(
        id
          ? `/notifications/${encodeURIComponent(id)}/read`
          : "/notifications/read-all",
        {},
      ),
  };
}
