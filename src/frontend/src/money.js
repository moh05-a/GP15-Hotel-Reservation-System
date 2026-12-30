// The billing and front desk APIs send whole fils. 1 JOD = 1000 fils.
export const jod = (fils) => (fils / 1000).toFixed(3) + " JOD";
export const when = (seconds) =>
  new Date(seconds * 1000).toLocaleString("en-GB", {
    timeZone: "Asia/Amman",
    dateStyle: "medium",
    timeStyle: "short",
  });
