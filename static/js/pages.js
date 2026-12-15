function initializeCoursePage() {
  const searchInput = document.getElementById("courseSearch");
  const cards = Array.from(document.querySelectorAll(".course-card"));
  const noResults = document.getElementById("noResults");
  const lessonPanel = document.getElementById("lessonPanel");
  const lessonTitle = document.getElementById("lessonTitle");
  const lessonDescription = document.getElementById("lessonDescription");
  const lessonPoints = document.getElementById("lessonPoints");
  const quizQuestion = document.getElementById("quizQuestion");
  const quizOptions = document.getElementById("quizOptions");
  const quizScore = document.getElementById("quizScore");

  if (!searchInput) return;

  searchInput.addEventListener("input", () => {
    const query = searchInput.value.trim().toLowerCase();
    let matches = 0;
    cards.forEach((card) => {
      const visible = card.dataset.course.includes(query);
      card.classList.toggle("hidden", !visible);
      if (visible) matches += 1;
    });
    noResults.style.display = matches === 0 ? "block" : "none";
  });

  const lessonData = {
    "Python Programming": {
      description: "Python is a beginner-friendly language used for web apps, automation, data and AI.",
      points: ["Variables and data types", "Conditions and loops", "Functions and modules"],
      question: "Which keyword starts a function in Python?",
      options: ["function", "def", "func"],
      answer: "def"
    },
    "Web Development": {
      description: "Web development combines structure, presentation and browser behaviour.",
      points: ["HTML creates structure", "CSS creates visual style", "JavaScript creates interaction"],
      question: "Which language primarily controls page appearance?",
      options: ["HTML", "CSS", "Python"],
      answer: "CSS"
    },
    "Artificial Intelligence": {
      description: "AI systems perform tasks that typically require human-like reasoning or perception.",
      points: ["Models learn patterns", "Data quality matters", "Evaluate outcomes responsibly"],
      question: "What is an AI model trained to learn?",
      options: ["Patterns", "Electricity", "Only text"],
      answer: "Patterns"
    },
    "Data Structures": {
      description: "Data structures organize information so algorithms can process it efficiently.",
      points: ["Lists store ordered elements", "Stacks use last-in, first-out", "Trees represent hierarchy"],
      question: "Which structure follows last-in, first-out?",
      options: ["Queue", "Stack", "List"],
      answer: "Stack"
    },
    "Machine Learning": {
      description: "Machine learning trains models to make predictions from examples.",
      points: ["Training data teaches the model", "Test data measures performance", "Models can be biased"],
      question: "What is used to measure model performance?",
      options: ["Test data", "Only internet ads", "Display resolution"],
      answer: "Test data"
    },
    "Cybersecurity": {
      description: "Cybersecurity protects systems, networks and data from unauthorized activity.",
      points: ["Use strong authentication", "Validate user input", "Keep software updated"],
      question: "What should an application do with untrusted input?",
      options: ["Ignore it", "Validate it", "Run it directly"],
      answer: "Validate it"
    }
  };

  document.querySelectorAll(".course-button[data-course-name]").forEach((button) => {
    button.addEventListener("click", () => openLesson(button.dataset.courseName));
  });

  function openLesson(courseName) {
    const lesson = lessonData[courseName];
    lessonTitle.textContent = courseName;
    lessonDescription.textContent = lesson.description;
    lessonPoints.innerHTML = "";
    lesson.points.forEach((point) => {
      const item = document.createElement("li");
      item.textContent = point;
      lessonPoints.appendChild(item);
    });
    quizQuestion.textContent = lesson.question;
    quizOptions.innerHTML = "";
    lesson.options.forEach((option) => {
      const label = document.createElement("label");
      label.className = "quiz-option";
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "quiz";
      radio.value = option;
      label.append(radio, ` ${option}`);
      quizOptions.appendChild(label);
    });
    quizScore.textContent = "";
    quizOptions.dataset.answer = lesson.answer;
    lessonPanel.classList.add("active");
    lessonPanel.scrollIntoView({ behavior: "smooth" });
  }

  document.getElementById("closeLesson").addEventListener("click", () => {
    lessonPanel.classList.remove("active");
  });

  document.getElementById("submitQuiz").addEventListener("click", () => {
    const selected = quizOptions.querySelector("input[name='quiz']:checked");
    if (!selected) {
      quizScore.textContent = "Please select an answer.";
      return;
    }
    quizScore.textContent = selected.value === quizOptions.dataset.answer
      ? "Correct! Score: 1/1"
      : `Not quite. Score: 0/1. The answer is ${quizOptions.dataset.answer}.`;
  });
}

function initializeChatPage() {
  const form = document.getElementById("chatForm");
  if (!form) return;

  const input = document.getElementById("chatInput");
  const messages = document.getElementById("chatMessages");
  const typing = document.getElementById("typingIndicator");
  const clearButton = document.getElementById("clearChat");

  function addMessage(text, sender) {
    const message = document.createElement("div");
    message.className = `message ${sender}`;
    message.textContent = text;
    messages.appendChild(message);
    messages.scrollTop = messages.scrollHeight;
  }

  function getResponse(message) {
    const text = message.toLowerCase().trim();
    if (!text) return "Please type a question.";
    if (/^(hi|hello|hey)\b/.test(text)) return "Hello! What would you like to learn today?";
    if (text.includes("python")) return "Python is beginner-friendly. Start with variables, conditions, loops, functions and lists, then build a small project.";
    if (text.includes("javascript") || text.includes(" js ")) return "JavaScript makes web pages interactive. Practice variables, functions, DOM events and arrays with small browser examples.";
    if (text.includes("machine learning") || text.includes("ai") || text.includes("artificial intelligence")) return "AI systems learn patterns or apply rules to perform tasks. Machine learning trains a model using data, then evaluates it with new examples.";
    if (text.includes("study") || text.includes("learn")) return "Try a simple routine: explain the topic, practice examples, complete a quiz, and review mistakes.";
    if (text.includes("thank")) return "You are welcome. Keep practising!";
    if (text.includes("help") || text.includes("code") || text.includes("programming")) return "Start by defining the problem, break it into small steps, write pseudocode, implement it, and test with several inputs.";
    return "I can help with programming, Python, JavaScript, AI, machine learning, and general study questions.";
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) {
      input.focus();
      return;
    }

    addMessage(text, "user");
    input.value = "";
    typing.classList.add("active");
    messages.appendChild(typing);

    window.setTimeout(() => {
      typing.classList.remove("active");
      addMessage(getResponse(text), "assistant");
    }, 550);
  });

  clearButton.addEventListener("click", () => {
    messages.innerHTML = '<div class="message assistant">Chat cleared. How can I help?</div>';
    input.value = "";
    input.focus();
  });
}

initializeCoursePage();
initializeChatPage();
