from llama_cpp import Llama
import json
from pathlib import Path
from tqdm import tqdm
import dotenv
import os
from utils.themes_feelings import feelings, themes
# Load environment variables from .env file
dotenv.load_dotenv()

model_path = os.getenv("ModelAnalyzerPath")

print("Loading model... (this might take a moment)")
# 1. Load the model (Change the path to where your Qwen GGUF is saved)
llm = Llama(
    model_path=model_path, 
    n_gpu_layers=-1, # Uses your Mac's M2 Pro Metal GPU
    verbose=False
)
print("Model loaded successfully!")

# Check if the processed_output folder exists, if not create it
output_dir = Path("processed_output")
output_dir.mkdir(exist_ok=True)

print("Processing lyrics...")
# Read from the input folder
input_dir = Path("lyrics_dataset")

# Get a list of all JSON files in the input directory (including subdirectories)
json_files = list(input_dir.glob("**/*.json"))
print(f"Found {len(json_files)} JSON files to process.")

# 2. Define the exact JSON rules
# The model physically cannot output a word that isn't in this list
strict_schema = {
    "type": "object",
    "properties": {
        "theme_label": {
            "type": "string",
            "enum": themes
        },
        "feelings": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": feelings
            }
        }
    },
    "required": ["theme_label", "feelings"]
}

# Iterate over all JSON files in the input folder measure progress with tqdm
for json_file in tqdm(input_dir.glob("**/*.json"), desc="Processing JSON files"):
    # check if the file was already processed (if a file with the same name exists in the output folder, skip it)
    output_file = output_dir / f"{json_file.stem}_processed.json"
    if output_file.exists():
        print(f"Skipping {json_file.name} (already processed)")
        continue
    
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        # Process the data as needed (for example, you can extract the lyrics)
        lyrics = data.get("lyrics", "")
        genre = data.get("genre", "unknown")

    if not lyrics and "tango" not in genre.lower():
        continue  # Skip if no lyrics or genre doesn't mention tango
    else:
        print(f"Analyzing lyrics for {data['song_id']}-{data['title']}... (this might take a few seconds)")
        # 4. Run the model with the schema enforced!
        try: 
            response = llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert Tango poetry analyzer. Read the Spanish lyrics and extract the theme and feelings in English."},
                    {"role": "user", "content": f"LYRICS:\n{lyrics}"}
                ],
                response_format={
                    "type": "json_object",
                    "schema": strict_schema,
                },
                temperature=0.1,
                max_tokens=2000
            )

            # Print the final, guaranteed-to-be-clean JSON
            output = response["choices"][0]["message"]["content"]
            data2 = data.copy()  # Create a copy of the original data
            try:
                parsed_data = json.loads(output)
                # Update the copy with the new fields
                data2.update(parsed_data) 
            except json.JSONDecodeError as e:
                print(f"⚠️ Warning: Model output invalid JSON for '{data.get('title')}'. Skipping.")
                print(f"Raw output was: {output}")
                # Assign safe defaults so the CSV writer doesn't crash
                data2.update({
                    "theme_label": "other", 
                    "feelings": []
                })
            output_path = output_dir / f"{json_file.stem}_processed.json"
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data2, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"⚠️ Error processing {json_file.name}: {e}")
            continue
print("All files processed! Check the 'processed_output' folder for results.")