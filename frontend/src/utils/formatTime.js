// 서버 시각은 시간대 표시가 없는 UTC 이므로 'Z'를 붙여 한국 시간으로 보여줍니다
export function formatTime(value) {
  const utc = /Z|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`;
  return new Date(utc).toLocaleString("ko-KR", {
    timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false,
  });
}
