from flask import Flask, render_template, request
import pandas as pd
import os

app = Flask(__name__)
UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/grade', methods=['POST'])
def grade():
    answer_file = request.files['answer']
    student_file = request.files['student']

    answer_path = os.path.join(UPLOAD_FOLDER, 'answer.csv')
    student_path = os.path.join(UPLOAD_FOLDER, 'student.csv')

    answer_file.save(answer_path)
    student_file.save(student_path)

    # Đọc file CSV
    answer_df = pd.read_csv(answer_path)
    student_df = pd.read_csv(student_path)

    results = []
    for index, row in student_df.iterrows():
        score = 0
        for q in answer_df.columns:
            if q in row and row[q] == answer_df[q][0]:
                score += 1
        results.append({'name': row['name'], 'score': score})

    return render_template('result.html', results=results)

if __name__ == '__main__':
    app.run(debug=True)
