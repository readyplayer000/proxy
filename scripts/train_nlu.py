import os
import json
import pickle
import argparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

# Path settings
DATA_PATH = "scripts/nlu_data.json"
MODELS_DIR = "models"
VECTORIZER_PATH = os.path.join(MODELS_DIR, "vectorizer.pkl")
CLASSIFIER_PATH = os.path.join(MODELS_DIR, "clf.pkl")

def train_model():
    print(f"Loading training data from {DATA_PATH}...")
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(f"Training dataset not found at {DATA_PATH}")
        
    with open(DATA_PATH, "r") as f:
        data = json.load(f)
        
    sentences = []
    labels = []
    
    for intent, utterances in data.items():
        for utterance in utterances:
            sentences.append(utterance.lower())
            labels.append(intent)
            
    print(f"Loaded {len(sentences)} sample utterances across {len(data.keys())} intents.")
    
    # 1. Feature Extraction (TF-IDF Vectorizer)
    print("Extracting features using TF-IDF...")
    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    X = vectorizer.fit_transform(sentences)
    
    # 2. Train Logistic Regression Classifier
    print("Training Logistic Regression classifier...")
    classifier = LogisticRegression(C=1.0, max_iter=200)
    classifier.fit(X, labels)
    
    # 3. Save serialized models
    os.makedirs(MODELS_DIR, exist_ok=True)
    
    print(f"Saving vectorizer to {VECTORIZER_PATH}...")
    with open(VECTORIZER_PATH, "wb") as f:
        pickle.dump(vectorizer, f)
        
    print(f"Saving classifier to {CLASSIFIER_PATH}...")
    with open(CLASSIFIER_PATH, "wb") as f:
        pickle.dump(classifier, f)
        
    print("Training complete! NLU models successfully generated.")
    return vectorizer, classifier

def verify_model(vectorizer=None, classifier=None):
    if not vectorizer or not classifier:
        if not os.path.exists(VECTORIZER_PATH) or not os.path.exists(CLASSIFIER_PATH):
            print("Model files not found. Please train the model first.")
            return
            
        with open(VECTORIZER_PATH, "rb") as f:
            vectorizer = pickle.load(f)
        with open(CLASSIFIER_PATH, "rb") as f:
            classifier = pickle.load(f)
            
    print("\n--- Verifying NLU Predictions ---")
    test_queries = [
        "can you compose a message for bob at example dot com",
        "add a cloud levitation shoe to my shopping cart",
        "play buoyancy soundtrack",
        "wake me up in five minutes please",
        "how hot is it in paris today",
        "grab a screenshot of my current screen",
        "water the flower bed in 2 hours",
        "search wikipedia for absolute zero temperature",
        "shut off the kitchen lighting",
        "play a track that feels like walking in rain",
        "set system volume to 40",
        "lock my computer screen now",
        "launch notepad"
    ]
    
    for query in test_queries:
        X = vectorizer.transform([query.lower()])
        prediction = classifier.predict(X)[0]
        probs = classifier.predict_proba(X)[0]
        max_prob = max(probs)
        print(f"Query: '{query}' => Predicted: {prediction} ({max_prob * 100:.1f}%)")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train or verify the Antigravity NLU intent classifier.")
    parser.add_argument("--verify", action="store_true", help="Load existing models and run test queries.")
    args = parser.parse_args()
    
    if args.verify:
        verify_model()
    else:
        v, c = train_model()
        verify_model(v, c)
