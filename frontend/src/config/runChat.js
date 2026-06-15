import axios from "axios";
const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || "http://127.0.0.1:5000";

const runChat = async (prompt, provider = "openai") => {
  const normalizedProvider = provider === "chatgpt" ? "openai" : provider;
  try {
    const response = await axios.post(`${API_BASE_URL}/chat`, {
      provider: normalizedProvider,
      messages: [
        { role: "user", content: prompt }
      ]
    });

    return response.data.reply;
  } catch (error) {
    console.error("Error calling chat API:", error);
    return "Something went wrong. Please try again later.";
  }
};

export default runChat;