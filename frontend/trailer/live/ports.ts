/** The two ports the trailer harness owns (T-0247/T-0250); both servers are started by Playwright. */
export const BACKEND_PORT = 8100;
export const FRONTEND_PORT = 5273;

export const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;
export const FRONTEND_URL = `http://localhost:${FRONTEND_PORT}`;
