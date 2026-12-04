import { createApp } from "./app.js";
import { createDb, seed } from "./db.js";

const port = Number(process.env.PORT || 3000);
createApp(seed(createDb())).listen(port, () => console.log(`orders-service on :${port}`));
