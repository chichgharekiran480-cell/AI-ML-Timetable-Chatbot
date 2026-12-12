# Import required libraries
import joblib
from pathlib import Path
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from app.normalizer import normalize_text


# Training Dataset
def get_training_data():

    data = {

        "faculty_by_subject": [
            "Who teaches Java?",
            "Who is the Java teacher?",
            "Who teaches Python?",
            "Who handles DBMS?",
            "Who teaches C programming?"
        ],

        "timetable_by_day": [
            "Show Monday timetable",
            "Show Tuesday timetable",
            "What classes are on Wednesday?",
            "Show Friday timetable",
            "What is today's timetable?"
        ],

        "subject_timing": [
            "What is the timing of Java?",
            "When is the Python lecture?",
            "At what time is DBMS?",
            "Tell me Java class timing",
            "When does mathematics start?"
        ],

        "room_by_class": [
            "Which room is BCA in?",
            "Where does BCA third semester sit?",
            "Tell me the classroom of BCA",
            "Which room is assigned to BSc IT?",
            "Where is the BCA class?"
        ],

        "class_by_room": [
            "Which class uses room 101?",
            "What class is in room 102?",
            "Tell me the class in room 105",
            "Which students use room 101?",
            "Find the class in room 103"
        ],

        "faculty_schedule": [
            "Show faculty schedule",
            "Show teacher timetable",
            "When is the faculty available?",
            "Give me teacher schedule",
            "What classes does the faculty have?"
        ]
    }

    questions = []
    labels = []

    for intent, examples in data.items():
        for example in examples:
            questions.append(example)
            labels.append(intent)

    return questions, labels


# Intent Classifier Class
class IntentClassifier:

    def __init__(self, model_dir):

        self.model_dir = Path(model_dir)
        self.model_path = self.model_dir / "Intent_model.pkl"

        self.model_dir.mkdir(parents=True, exist_ok=True)

        self.pipeline = None

    # Model Training
    def train(self, questions, labels):

        if not questions or not labels:
            raise ValueError("Training data cannot be empty!")

        if len(questions) != len(labels):
            raise ValueError("Questions and labels must have equal length!")

        if len(set(labels)) < 2:
            raise ValueError("At least two intent categories are required!")

        normalized_questions = []

        for question in questions:

            if not isinstance(question, str) or not question.strip():
                raise ValueError("Invalid question in training data!")

            normalized_question = normalize_text(question)

            if not isinstance(normalized_question, str) or not normalized_question.strip():
                raise ValueError("Normalization produced empty text!")

            normalized_questions.append(normalized_question)

        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer()),
            ("classifier", LogisticRegression(max_iter=2500))
        ])

        self.pipeline.fit(normalized_questions, labels)

        self.save()

    # Save Model
    def save(self):

        if self.pipeline is None:
            raise ValueError("No trained model available to save!")

        self.model_dir.mkdir(parents=True, exist_ok=True)

        joblib.dump(self.pipeline, self.model_path)

    # Load Model
    def load(self):

        if self.model_path.exists():

            self.pipeline = joblib.load(self.model_path)

        else:
            raise FileNotFoundError("Trained model not found!")

    # Prediction
    def predict(self, text):

        if not isinstance(text, str) or not text.strip():

            return {
                "intent": "unknown",
                "confidence": 0.0
            }

        normalized_text = normalize_text(text)

        if not isinstance(normalized_text, str) or not normalized_text.strip():

            return {
                "intent": "unknown",
                "confidence": 0.0
            }

        if self.pipeline is None:
            self.load()

        probabilities = self.pipeline.predict_proba(
            [normalized_text]
        )[0]

        best_index = probabilities.argmax()

        intent = self.pipeline.classes_[best_index]

        confidence = float(probabilities[best_index])

        # Handle low-confidence predictions
        if confidence < 0.35:

            return {
                "intent": "unknown",
                "confidence": round(confidence, 2)
            }

        return {
            "intent": intent,
            "confidence": round(confidence, 2)
        }


# Multiple Questions Testing
if __name__ == "__main__":

    questions, labels = get_training_data()

    bot = IntentClassifier("models")

    bot.train(questions, labels)

    print(bot.predict("Who teaches Java?"))

    print(bot.predict("Show Monday timetable"))

    print(bot.predict("When is the Python lecture?"))

    print(bot.predict(""))

    print(bot.predict("Unknown question"))


# Public Prediction Function
def predict_intent(text):

    bot = IntentClassifier("models")

    bot.load()

    return bot.predict(text)