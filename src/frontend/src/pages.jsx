import Rooms from "./Rooms";
import Availability from "./Availability";
export const pages = [
  {
    id: "search",
    title: "Find a room",
    allow: "public",
    screen: Availability,
    canBook: false,
  },
  {
    id: "rooms",
    title: "Rooms",
    allow: "staff",
    screen: Rooms,
    canBook: false,
  },
];
