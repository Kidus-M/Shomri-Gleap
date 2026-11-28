export const ORDERS = [
  { id: "SH-20931", customer: "Abebe Trading", region: "Addis Ababa", total: 18450, status: "Delivered", date: "28 Nov" },
  { id: "SH-20930", customer: "Lalibela Coffee Co.", region: "Amhara", total: 6230, status: "In transit", date: "28 Nov" },
  { id: "SH-20929", customer: "Rift Valley Foods", region: "Oromia", total: 12980, status: "Packing", date: "27 Nov" },
  { id: "SH-20928", customer: "Harar Spice House", region: "Harari", total: 3410, status: "Delivered", date: "27 Nov" },
  { id: "SH-20927", customer: "Bahir Dar Textiles", region: "Amhara", total: 22760, status: "Delayed", date: "26 Nov" },
  { id: "SH-20926", customer: "Hawassa Fresh", region: "Sidama", total: 8120, status: "Delivered", date: "26 Nov" },
  { id: "SH-20925", customer: "Mekelle Builders", region: "Tigray", total: 31540, status: "In transit", date: "25 Nov" },
  { id: "SH-20924", customer: "Dire Dawa Logistics", region: "Dire Dawa", total: 4890, status: "Cancelled", date: "25 Nov" },
];

export const USERS = [
  { name: "Kidus Mesfin", email: "kidus@shomri.example", role: "Admin", lastSeen: "Now" },
  { name: "Dawit Haile", email: "dawit@shomri.example", role: "Editor", lastSeen: "12 min ago" },
  { name: "Liya Tadesse", email: "liya@shomri.example", role: "Editor", lastSeen: "1 h ago" },
  { name: "Yonas Kebede", email: "yonas@shomri.example", role: "Viewer", lastSeen: "Yesterday" },
  { name: "Hana Bekele", email: "hana@example.com", role: "Viewer", lastSeen: "2 days ago" },
  { name: "Samuel Girma", email: "samuel@example.com", role: "Viewer", lastSeen: "5 days ago" },
];

export const WEEKLY_REVENUE = [
  { week: "W40", value: 182 },
  { week: "W41", value: 205 },
  { week: "W42", value: 198 },
  { week: "W43", value: 231 },
  { week: "W44", value: 224 },
  { week: "W45", value: 262 },
  { week: "W46", value: 249 },
  { week: "W47", value: 288 },
];

export const birr = (n: number) => `ETB ${n.toLocaleString("en-US")}`;

export const STATUS_TONE: Record<string, string> = {
  Delivered: "bg-pine-50 text-pine-700",
  "In transit": "bg-[#eaecfb] text-chat",
  Packing: "bg-canvas text-ink-2",
  Delayed: "bg-[#fbf1dc] text-[#87590a]",
  Cancelled: "bg-[#fbe4e4] text-[#a12d2d]",
};
