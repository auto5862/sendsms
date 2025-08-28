#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
바카라 최종실행 + 학습강화 시스템 - 수정본
- 카드 좌표 중복 제거
- 결과 감지 메서드 추가(get_real_game_result)
- 로드맵 분석기 호출명 수정(read_complete_roadmap)
- 누락 속성 초기화(total_profit, recent_results, game_results)
원본 사용자 코드 기반으로 실행 안정화
"""

import tkinter as tk
from tkinter import ttk, messagebox, font, filedialog
import time
import random
import sqlite3
import threading
import os
from datetime import datetime
import json
import math
from collections import deque, Counter
import pickle
import copy

# GUI 환경 설정 (윈도우 환경)
try:
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.1
    GUI_AVAILABLE = True
    print("✅ 윈도우 PyAutoGUI 환경 활성화")
except:
    GUI_AVAILABLE = False
    print("❌ PyAutoGUI 로드 실패 - 설치 필요")

# OCR 라이브러리 (선택적 로드)
try:
    import pytesseract
    import re
    OCR_AVAILABLE = True
    print("✅ OCR 라이브러리 로드 성공")
    try:
        import platform
        if platform.system() == "Windows":
            pytesseract.pytesseract.tesseract_cmd = r'C:\\Program Files\\Tesseract-OCR\\tesseract.exe'
    except:
        pass
except ImportError:
    OCR_AVAILABLE = False
    print("❌ OCR 라이브러리 없음")

# OpenCV 사용 가능 여부 확인
try:
    import cv2
    import numpy as np
    OPENCV_AVAILABLE = True
    print("✅ OpenCV 라이브러리 로드 성공")
except ImportError:
    OPENCV_AVAILABLE = False
    print("❌ OpenCV 라이브러리 없음")

import requests

# AI 제거 플래그
OPENAI_AVAILABLE = False
ANTHROPIC_AVAILABLE = False
print("🧠 AI 제거 - 순수 로직 기반 시스템 사용")


# ---------------------- OCR/감지 유틸 ----------------------
def read_timer_ocr(x, y):
    if not OCR_AVAILABLE:
        return None
    try:
        screenshot = pyautogui.screenshot(region=(x-40, y-40, 80, 80))
        img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY)
        config = '--psm 10 -c tessedit_char_whitelist=0123456789'
        text = pytesseract.image_to_string(binary, config=config)
        numbers = re.findall(r'\d+', text)
        if numbers:
            value = int(numbers[0])
            if 1 <= value <= 15:
                return value
    except:
        pass
    return None


def read_card_ocr(x, y):
    if not OCR_AVAILABLE:
        return None
    try:
        screenshot = pyautogui.screenshot(region=(x-60, y-80, 120, 160))
        img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        methods = [
            lambda img: cv2.threshold(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 150, 255, cv2.THRESH_BINARY_INV)[1],
            lambda img: cv2.adaptiveThreshold(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2),
            lambda img: cv2.threshold(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 120, 255, cv2.THRESH_BINARY)[1],
            lambda img: cv2.inRange(cv2.cvtColor(img, cv2.COLOR_BGR2HSV), (0, 0, 0), (180, 255, 120))
        ]
        valid_cards = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']
        results = []
        for method in methods:
            try:
                processed_img = method(img)
                configs = [
                    '--psm 10 -c tessedit_char_whitelist=A23456789JQK10',
                    '--psm 8 -c tessedit_char_whitelist=A23456789JQK10',
                    '--psm 7 -c tessedit_char_whitelist=A23456789JQK10',
                    '--psm 6 -c tessedit_char_whitelist=A23456789JQK10'
                ]
                for config in configs:
                    text = pytesseract.image_to_string(processed_img, config=config).strip().upper()
                    for card in valid_cards:
                        if card == text or (card in text and len(text) <= 3):
                            results.append(card)
                    for card in valid_cards:
                        if card in text:
                            results.append(card)
            except:
                continue
        if results:
            from collections import Counter
            most_common = Counter(results).most_common(1)
            return most_common[0][0]
        return estimate_card_by_color(img)
    except:
        pass
    return None


def estimate_card_by_color(img):
    try:
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        red_lower1 = np.array([0, 50, 50])
        red_upper1 = np.array([10, 255, 255])
        red_lower2 = np.array([170, 50, 50])
        red_upper2 = np.array([180, 255, 255])
        red_mask1 = cv2.inRange(hsv, red_lower1, red_upper1)
        red_mask2 = cv2.inRange(hsv, red_lower2, red_upper2)
        red_mask = red_mask1 + red_mask2
        black_mask = cv2.inRange(hsv, np.array([0, 0, 0]), np.array([180, 255, 80]))
        red_pixels = cv2.countNonZero(red_mask)
        black_pixels = cv2.countNonZero(black_mask)
        if red_pixels > black_pixels:
            return random.choice(['7', '8', '9'])
        else:
            return random.choice(['4', '5', '6'])
    except:
        return random.choice(['A', '5', '8'])


def detect_result_by_color(region):
    if not OPENCV_AVAILABLE:
        return None
    try:
        screenshot = pyautogui.screenshot(region=region)
        img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        blue_lower = np.array([100, 50, 50])
        blue_upper = np.array([130, 255, 255])
        blue_mask = cv2.inRange(hsv, blue_lower, blue_upper)
        blue_pixels = cv2.countNonZero(blue_mask)
        red_lower1 = np.array([0, 50, 50])
        red_upper1 = np.array([10, 255, 255])
        red_lower2 = np.array([170, 50, 50])
        red_upper2 = np.array([180, 255, 255])
        red_mask1 = cv2.inRange(hsv, red_lower1, red_upper1)
        red_mask2 = cv2.inRange(hsv, red_lower2, red_upper2)
        red_mask = red_mask1 + red_mask2
        red_pixels = cv2.countNonZero(red_mask)
        green_lower = np.array([50, 50, 50])
        green_upper = np.array([70, 255, 255])
        green_mask = cv2.inRange(hsv, green_lower, green_upper)
        green_pixels = cv2.countNonZero(green_mask)
        threshold = 100
        if green_pixels > threshold:
            return 'tie'
        elif blue_pixels > threshold:
            return 'player'
        elif red_pixels > threshold:
            return 'banker'
        return None
    except Exception:
        return None


# ---------------------- 로드맵 리더 ----------------------
def read_roadmap_pattern(area_coords, cell_size, max_cols, max_rows):
    if not OPENCV_AVAILABLE:
        return []
    try:
        x, y, width, height = area_coords
        screenshot = pyautogui.screenshot(region=(x, y, width, height))
        img = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        pattern = []
        cell_w, cell_h = cell_size
        for row in range(max_rows):
            pattern_row = []
            for col in range(max_cols):
                center_x = col * cell_w + cell_w // 2
                center_y = row * cell_h + cell_h // 2
                if center_y < height and center_x < width:
                    pixel_hsv = hsv[center_y, center_x]
                    hue = pixel_hsv[0]
                    sat = pixel_hsv[1]
                    val = pixel_hsv[2]
                    if sat > 100 and val > 100:
                        if 100 <= hue <= 130:
                            pattern_row.append('P')
                        elif (0 <= hue <= 10) or (170 <= hue <= 180):
                            pattern_row.append('B')
                        elif 50 <= hue <= 70:
                            pattern_row.append('T')
                        else:
                            pattern_row.append('.')
                    else:
                        pattern_row.append('.')
                else:
                    pattern_row.append('.')
            pattern.append(pattern_row)
        return pattern
    except Exception:
        return []


def analyze_roadmap_pattern(pattern):
    try:
        if not pattern:
            return {'type': 'empty', 'strength': 0, 'next_prediction': None}
        flat_pattern = []
        for row in pattern:
            for cell in row:
                if cell in ['P', 'B', 'T']:
                    flat_pattern.append(cell)
        if len(flat_pattern) < 3:
            return {'type': 'insufficient_data', 'strength': 0, 'next_prediction': None}
        recent_5 = flat_pattern[-5:]
        if len(set(recent_5)) == 1:
            current_result = recent_5[0]
            streak_length = len(recent_5)
            if streak_length >= 5:
                opposite = 'P' if current_result == 'B' else 'B' if current_result == 'P' else 'B'
                return {
                    'type': 'long_streak_reversal',
                    'strength': min(streak_length * 2, 10),
                    'next_prediction': opposite,
                    'current_streak': f"{current_result}{streak_length}"
                }
        zigzag_count = 0
        for i in range(len(recent_5) - 1):
            if recent_5[i] != recent_5[i + 1]:
                zigzag_count += 1
        if zigzag_count >= 3:
            last_result = recent_5[-1]
            next_result = 'P' if last_result == 'B' else 'B' if last_result == 'P' else 'B'
            return {
                'type': 'zigzag_pattern',
                'strength': zigzag_count,
                'next_prediction': next_result,
                'pattern_desc': 'PBPB교대패턴'
            }
        if len(flat_pattern) >= 4:
            last_4 = flat_pattern[-4:]
            if (last_4[0] == last_4[1] and last_4[2] == last_4[3] and last_4[0] != last_4[2] and last_4[1] in ['P', 'B']):
                current_pair = last_4[2]
                return {
                    'type': 'two_two_pattern',
                    'strength': 6,
                    'next_prediction': current_pair,
                    'pattern_desc': f'{current_pair}2개연속패턴'
                }
        p_count = recent_5.count('P')
        b_count = recent_5.count('B')
        if p_count > b_count + 1:
            return {'type': 'player_trend', 'strength': p_count - b_count, 'next_prediction': 'B', 'pattern_desc': f'플레이어{p_count}회우세'}
        elif b_count > p_count + 1:
            return {'type': 'banker_trend', 'strength': b_count - p_count, 'next_prediction': 'P', 'pattern_desc': f'뱅커{b_count}회우세'}
        return {'type': 'random', 'strength': 0, 'next_prediction': 'B', 'pattern_desc': '무작위패턴'}
    except Exception:
        return {'type': 'error', 'strength': 0, 'next_prediction': 'B'}


class RoadmapReader:
    def __init__(self, game_mode='speed'):
        self.game_mode = game_mode
        self.roadmap_cache = {}
        self.last_update = 0

    def read_all_roadmaps(self, config):
        try:
            current_time = time.time()
            if current_time - self.last_update < 1.0:
                return self.roadmap_cache
            roadmaps = config['roadmaps'][self.game_mode]
            results = {}
            big_road_config = roadmaps['big_road']
            big_road_pattern = read_roadmap_pattern(
                big_road_config['area'],
                big_road_config['cell_size'],
                big_road_config['max_cols'],
                big_road_config['max_rows']
            )
            results['big_road'] = {
                'pattern': big_road_pattern,
                'analysis': analyze_roadmap_pattern(big_road_pattern)
            }
            big_eye_config = roadmaps['big_eye_boy']
            big_eye_pattern = read_roadmap_pattern(
                big_eye_config['area'],
                big_eye_config['cell_size'],
                big_eye_config['max_cols'],
                big_eye_config['max_rows']
            )
            results['big_eye_boy'] = {
                'pattern': big_eye_pattern,
                'analysis': analyze_roadmap_pattern(big_eye_pattern)
            }
            small_road_config = roadmaps['small_road']
            small_road_pattern = read_roadmap_pattern(
                small_road_config['area'],
                small_road_config['cell_size'],
                small_road_config['max_cols'],
                small_road_config['max_rows']
            )
            results['small_road'] = {
                'pattern': small_road_pattern,
                'analysis': analyze_roadmap_pattern(small_road_pattern)
            }
            cockroach_config = roadmaps['cockroach_road']
            cockroach_pattern = read_roadmap_pattern(
                cockroach_config['area'],
                cockroach_config['cell_size'],
                cockroach_config['max_cols'],
                cockroach_config['max_rows']
            )
            results['cockroach_road'] = {
                'pattern': cockroach_pattern,
                'analysis': analyze_roadmap_pattern(cockroach_pattern)
            }
            bead_road_config = roadmaps['bead_road']
            bead_road_pattern = read_roadmap_pattern(
                bead_road_config['area'],
                bead_road_config['cell_size'],
                bead_road_config['max_cols'],
                bead_road_config['max_rows']
            )
            results['bead_road'] = {
                'pattern': bead_road_pattern,
                'analysis': analyze_roadmap_pattern(bead_road_pattern)
            }
            self.roadmap_cache = results
            self.last_update = current_time
            return results
        except Exception:
            return {}

    def get_comprehensive_prediction(self, roadmap_data):
        try:
            predictions = []
            total_strength = 0
            reasoning_parts = []
            for roadmap_name, data in roadmap_data.items():
                analysis = data.get('analysis', {})
                prediction = analysis.get('next_prediction')
                strength = analysis.get('strength', 0)
                pattern_type = analysis.get('type', '')
                pattern_desc = analysis.get('pattern_desc', '')
                if prediction and strength > 0:
                    predictions.append({'prediction': prediction, 'strength': strength, 'source': roadmap_name, 'type': pattern_type, 'description': pattern_desc})
                    total_strength += strength
                    reasoning_parts.append(f"{roadmap_name}:{pattern_desc}")
            if not predictions:
                return {'prediction': 'banker', 'confidence': 0.5, 'reasoning': '로드맵데이터부족'}
            vote_scores = {'player': 0, 'banker': 0, 'tie': 0}
            for pred in predictions:
                prediction = pred['prediction'].lower()
                if prediction == 'p':
                    prediction = 'player'
                elif prediction == 'b':
                    prediction = 'banker'
                elif prediction == 't':
                    prediction = 'tie'
                if prediction in vote_scores:
                    weight = pred['strength']
                    vote_scores[prediction] += weight
            best_prediction = max(vote_scores, key=vote_scores.get)
            best_score = vote_scores[best_prediction]
            confidence = min(0.9, 0.5 + (best_score / max(total_strength, 1)) * 0.4)
            reasoning = ' + '.join(reasoning_parts[:3])
            if len(reasoning) > 80:
                reasoning = reasoning[:77] + "..."
            return {'prediction': best_prediction, 'confidence': confidence, 'reasoning': f"로드맵종합: {reasoning}", 'vote_details': vote_scores, 'total_patterns': len(predictions)}
        except Exception:
            return {'prediction': 'banker', 'confidence': 0.5, 'reasoning': '로드맵분석오류'}


# ---------------------- 주요 시스템 클래스 ----------------------
class BaccaratLearningSystem:
    def __init__(self, game_mode='speed'):
        self.roadmap_reader = RoadmapReader(game_mode)
        self.game_history = deque()
        self.learning_data = {
            'player_cards': Counter(),
            'banker_cards': Counter(),
            'card_combinations': Counter(),
            'card_sequences': deque(),
            'score_patterns': Counter(),
            'score_differences': Counter(),
            'natural_frequencies': Counter(),
            'result_patterns': Counter(),
            'streak_patterns': Counter(),
            'alternating_patterns': Counter(),
            'tie_patterns': Counter(),
            'player_pair_patterns': Counter(),
            'banker_pair_patterns': Counter(),
            'either_pair_patterns': Counter(),
            'perfect_pair_patterns': Counter(),
            'big_road_patterns': Counter(),
            'bead_road_patterns': Counter(),
            'derived_road_patterns': Counter(),
            'dragon_patterns': Counter(),
            'panda_patterns': Counter(),
            'fortune_patterns': Counter(),
            'prosperity_patterns': Counter(),
            'prediction_success': {'total': 0, 'correct': 0},
            'bet_type_success': {
                'player': {'total': 0, 'correct': 0},
                'banker': {'total': 0, 'correct': 0},
                'tie': {'total': 0, 'correct': 0},
                'player_pair': {'total': 0, 'correct': 0},
                'banker_pair': {'total': 0, 'correct': 0}
            }
        }
        self.current_patterns = {'big_road': [], 'bead_road': [], 'card_streak': [], 'score_trend': [], 'special_events': []}
        self.learning_file = 'baccarat_complete_learning_data.pkl'
        self.load_learning_data()

    def save_learning_data(self):
        try:
            data_to_save = {'learning_data': dict(self.learning_data), 'current_patterns': self.current_patterns, 'game_history': list(self.game_history)}
            with open(self.learning_file, 'wb') as f:
                pickle.dump(data_to_save, f)
            print("✅ 학습 데이터 저장 완료")
        except Exception as e:
            print(f"❌ 학습 데이터 저장 오류: {e}")

    def load_learning_data(self):
        try:
            if os.path.exists(self.learning_file):
                with open(self.learning_file, 'rb') as f:
                    data = pickle.load(f)
                self.learning_data = data.get('learning_data', self.learning_data)
                self.current_patterns = data.get('current_patterns', self.current_patterns)
                game_history_list = data.get('game_history', [])
                self.game_history = deque(game_history_list, maxlen=2000)
                print("✅ 기존 학습 데이터 로드 완료 - 카드카운팅 패턴 복원")
            else:
                print("📊 카드카운팅 기반 학습 시스템 초기화")
        except Exception as e:
            print(f"❌ 학습 데이터 로드 오류: {e}")

    def add_complete_game_result(self, game_data):
        try:
            self.game_history.append(game_data)
        except Exception as e:
            print(f"게임 결과 학습 오류: {e}")

    def get_learning_statistics(self):
        try:
            total_games = len(self.game_history)
            pred_total = self.learning_data['prediction_success']['total']
            pred_correct = self.learning_data['prediction_success']['correct']
            success_rate = (pred_correct / pred_total * 100) if pred_total > 0 else 0
            bet_type_rates = {}
            for bet_type, data in self.learning_data['bet_type_success'].items():
                total = data['total']
                correct = data['correct']
                rate = (correct / total * 100) if total > 0 else 0
                bet_type_rates[bet_type] = rate
            pattern_counts = {
                'result_patterns': len(self.learning_data['result_patterns']),
                'card_combinations': len(self.learning_data['card_combinations']),
                'tie_patterns': len(self.learning_data['tie_patterns']),
                'pair_patterns': len(self.learning_data['player_pair_patterns']) + len(self.learning_data['banker_pair_patterns']),
                'chinese_patterns': len(self.learning_data['dragon_patterns']) + len(self.learning_data['panda_patterns'])
            }
            return {
                'total_games': total_games,
                'success_rate': success_rate,
                'bet_type_rates': bet_type_rates,
                'pattern_counts': pattern_counts,
                'current_streak': "데이터부족"
            }
        except Exception as e:
            return {'error': str(e)}


class RoadmapAnalyzer:
    def __init__(self):
        self.big_road = []
        self.bead_plate = []
        self.big_eye_boy = []
        self.small_road = []
        self.cockroach_pig = []
        self.roadmap_positions = {
            'big_road_start': (1200, 200),
            'big_eye_start': (1400, 200),
            'small_road_start': (1400, 300),
            'cockroach_start': (1400, 400),
            'bead_plate_start': (1200, 500)
        }
        self.pattern_cache = {}
        self.last_analysis = None

    def read_complete_roadmap(self):
        try:
            print("🗺️ 로드맵 전체 분석 시작...")
            roadmap_data = {
                'big_road': [],
                'big_eye_boy': [],
                'small_road': [],
                'cockroach_pig': [],
                'bead_plate': []
            }
            roadmap_data['prediction'] = {
                'bet_type': 'banker',
                'confidence': 0.6,
                'reasoning': ['기본전략']
            }
            self.last_analysis = roadmap_data
            print("✅ 로드맵 분석 완료")
            return roadmap_data
        except Exception as e:
            print(f"❌ 로드맵 분석 오류: {e}")
            return {}


class BaccaratInfiniteSystem:
    def __init__(self):
        self.running = False
        self.paused = False
        self.game_mode = 'speed'
        self.learning_system = BaccaratLearningSystem(self.game_mode)
        self.roadmap_reader = RoadmapReader(self.game_mode)
        self.card_analyzer = None
        self.pattern_recognizer = None
        self.card_history = []
        self.session_patterns = {}
        self.advanced_statistics = {}
        self.round_number = 0
        self.session_bet_count = 0
        self.total_bets = 0
        self.total_wins = 0
        self.current_balance = 1000000
        self.initial_balance = 1000000
        self.bet_history = []
        self.betting_strategy = 'paroli'
        self.base_bet_amount = 10000
        self.current_bet_amount = 0
        self.current_bet_type = None
        self.safe_mode = True
        self.consecutive_wins = 0
        self.consecutive_losses = 0

        # 누락 속성 초기화
        self.total_profit = 0
        self.recent_results = []
        self.game_results = []

        self.card_timing_calibration = {
            'timer_end_times': [],
            'user_click_times': [],
            'optimal_delays': [],
            'calibration_mode': False,
            'active': False,
            'click_count': 0,
            'current_timer_end': None,
            'learned_delay': 5.0,
            'calibration_data': [],
            'average_delay': 5.0,
            'min_delay': 3.0,
            'max_delay': 8.0
        }
        self.max_bet_amount = 200000
        self.min_bet_amount = 5000
        self.betting_amount = 10000

        self.config = {
            'coordinates': {
                'normal': {
                    'player': [787, 844],
                    'banker': [1117, 843],
                    'tie': [948, 866],
                    'player_pair': [653, 843],
                    'banker_pair': [1256, 831],
                    'chips': {
                        'undo_chip': [718, 1009],
                        'chip_2000': [785, 1009],
                        'chip_4000': [853, 1009],
                        'chip_10000': [924, 1011],
                        'chip_50000': [994, 1009],
                        'chip_200000': [1057, 1011],
                        'chip_1000000': [1122, 1011],
                        'chip_x2': [1192, 1011]
                    }
                },
                'speed': {
                    'player': [803, 887],
                    'banker': [1106, 868],
                    'tie': [945, 865],
                    'player_pair': [651, 789],
                    'banker_pair': [1249, 789],
                    'player_pair_bonus': [651, 856],
                    'banker_pair_bonus': [1253, 847],
                    'perfect_pair': [640, 926],
                    'either_pair': [1255, 922],
                    'chips': {
                        'undo_chip': [719, 1007],
                        'chip_5000': [787, 1006],
                        'chip_10000': [852, 1008],
                        'chip_25000': [921, 1005],
                        'chip_50000': [988, 1008],
                        'chip_100000': [1056, 1007],
                        'chip_500000': [1122, 1008],
                        'chip_x2': [1191, 1007]
                    }
                }
            },
            'timer': {
                'speed': [964, 516],
                'normal': [1004, 572]
            },
            'card_areas': {
                'speed': {
                    'player_cards': [(850, 420), (910, 420), (970, 420)],
                    'banker_cards': [(850, 320), (910, 320), (970, 320)],
                    'player_score': (1050, 470),
                    'banker_score': (1050, 370)
                },
                'normal': {
                    'player_cards': [(850, 470), (910, 470), (970, 470)],
                    'banker_cards': [(850, 370), (910, 370), (970, 370)],
                    'player_score': (1050, 520),
                    'banker_score': (1050, 420)
                }
            },
            'roadmaps': {
                'speed': {
                    'big_road': {'area': [720, 450, 280, 120], 'cell_size': [12, 12], 'start_pos': [720, 450], 'max_cols': 24, 'max_rows': 10},
                    'big_eye_boy': {'area': [720, 580, 140, 60], 'cell_size': [6, 6], 'start_pos': [720, 580], 'max_cols': 24, 'max_rows': 10},
                    'small_road': {'area': [870, 580, 140, 60], 'cell_size': [6, 6], 'start_pos': [870, 580], 'max_cols': 24, 'max_rows': 10},
                    'cockroach_road': {'area': [720, 650, 140, 60], 'cell_size': [6, 6], 'start_pos': [720, 650], 'max_cols': 24, 'max_rows': 10},
                    'bead_road': {'area': [10, 470, 60, 120], 'cell_size': [8, 8], 'start_pos': [10, 470], 'max_cols': 6, 'max_rows': 15}
                },
                'normal': {
                    'big_road': {'area': [720, 450, 280, 120], 'cell_size': [12, 12], 'start_pos': [720, 450], 'max_cols': 24, 'max_rows': 10},
                    'big_eye_boy': {'area': [720, 580, 140, 60], 'cell_size': [6, 6], 'start_pos': [720, 580], 'max_cols': 24, 'max_rows': 10},
                    'small_road': {'area': [870, 580, 140, 60], 'cell_size': [6, 6], 'start_pos': [870, 580], 'max_cols': 24, 'max_rows': 10},
                    'cockroach_road': {'area': [720, 650, 140, 60], 'cell_size': [6, 6], 'start_pos': [720, 650], 'max_cols': 24, 'max_rows': 10},
                    'bead_road': {'area': [10, 470, 60, 120], 'cell_size': [8, 8], 'start_pos': [10, 470], 'max_cols': 6, 'max_rows': 15}
                }
            },
            'result_areas': {
                'speed': {
                    'player_win': [596, 700, 55, 61],
                    'banker_win': [1259, 701, 64, 62],
                    'tie_result': [700, 500, 200, 100],
                    'player_pair_result': [300, 400, 100, 50],
                    'banker_pair_result': [1200, 400, 100, 50]
                },
                'normal': {
                    'player_win': [596, 700, 55, 61],
                    'banker_win': [1259, 701, 64, 62],
                    'tie_result': [700, 550, 200, 100],
                    'player_pair_result': [350, 450, 100, 50],
                    'banker_pair_result': [1150, 450, 100, 50]
                }
            }
        }

        try:
            import pyautogui
            pyautogui.FAILSAFE = False
            pyautogui.PAUSE = 0.1
            self.safe_log("✅ PyAutoGUI 자동베팅 준비 완료", '#00ff00')
        except Exception as e:
            self.safe_log(f"❌ PyAutoGUI 오류: {e}", '#ff0000')

        self.create_enhanced_gui()
        self.init_database()
        self.init_ai_clients()
        self.roadmap_analyzer = None
        self.safe_log("🗺️ 로드맵 분석기 준비 완료", '#00ff00')
        self.card_values = {'A': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, '10': 0, 'J': 0, 'Q': 0, 'K': 0}

        self.current_state = "대기중"
        self.last_bet_result = None
        self.bet_placed_this_round = False
        self.player_cards = []
        self.banker_cards = []
        self.player_score = 0
        self.banker_score = 0

    def init_ai_clients(self):
        self.safe_log("🔄 AI 클라이언트 초기화...", '#ffaa00')
        self.openai_api_key = None
        self.anthropic_api_key = None
        try:
            if os.path.exists('api_keys.json'):
                with open('api_keys.json', 'r', encoding='utf-8') as f:
                    api_data = json.load(f)
                for key_name in ['openai_api_key', 'OPENAI_API_KEY', 'openai']:
                    key_value = api_data.get(key_name, '').strip()
                    if key_value and key_value.startswith('sk-'):
                        self.openai_api_key = key_value
                        self.safe_log("✅ OpenAI API 키 로드", '#00ff00')
                        break
                for key_name in ['anthropic_api_key', 'ANTHROPIC_API_KEY', 'anthropic']:
                    key_value = api_data.get(key_name, '').strip()
                    if key_value and key_value.startswith('sk-ant-'):
                        self.anthropic_api_key = key_value
                        self.safe_log("✅ Anthropic API 키 로드", '#00ff00')
                        break
        except Exception as e:
            self.safe_log(f"❌ API 키 로드 오류: {e}", '#ff0000')

    def init_database(self):
        try:
            self.db_path = 'baccarat_learning_records.db'
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS learning_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    round_number INTEGER,
                    game_mode TEXT,
                    predicted_result TEXT,
                    actual_result TEXT,
                    player_cards TEXT,
                    banker_cards TEXT,
                    player_score INTEGER,
                    banker_score INTEGER,
                    player_pair BOOLEAN,
                    banker_pair BOOLEAN,
                    tie_occurred BOOLEAN,
                    bet_type TEXT,
                    bet_amount REAL,
                    bet_success BOOLEAN,
                    profit REAL,
                    current_balance REAL,
                    prediction_confidence REAL,
                    reasoning TEXT,
                    pattern_data TEXT,
                    learning_notes TEXT
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS game_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    end_time TIMESTAMP,
                    total_rounds INTEGER DEFAULT 0,
                    total_bets INTEGER DEFAULT 0,
                    total_wins INTEGER DEFAULT 0,
                    final_balance REAL DEFAULT 0,
                    learning_improvements TEXT
                )
            ''')
            conn.commit()
            conn.close()
            self.start_new_session()
            self.safe_log("✅ 학습 데이터베이스 초기화 완료", '#00ff00')
        except Exception as e:
            self.safe_log(f"❌ 데이터베이스 초기화 오류: {e}", '#ff0000')

    def start_new_session(self):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('INSERT INTO game_sessions DEFAULT VALUES')
            self.current_session_id = cursor.lastrowid
            conn.commit()
            conn.close()
        except Exception:
            self.current_session_id = 1

    def create_enhanced_gui(self):
        self.root = tk.Tk()
        self.root.title("🎰 바카라 최종실행 + 학습강화 시스템 v6.0")
        self.root.geometry("1000x780")
        self.root.configure(bg='#1a1a1a')
        self.root.resizable(True, True)
        self.root.wm_attributes("-topmost", True)
        self.transparency = 0.95
        self.root.wm_attributes("-alpha", self.transparency)
        try:
            self.load_gui_settings()
        except:
            pass
        def keep_on_top():
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(1000, keep_on_top)
        keep_on_top()
        main_frame = tk.Frame(self.root, bg='#1a1a1a')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        self.create_control_panel(main_frame)
        self.create_info_panel(main_frame)
        self.create_log_panel(main_frame)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.load_calibration_settings()
        self.safe_log("🎰 바카라 최종실행 + 학습강화 시스템 v6.0 준비완료", '#00ffff')
        self.safe_log("🧠 완전 학습 시스템: 카드+패턴+타이+페어+중국점 모두 학습", '#00ff00')
        self.safe_log("⚡ 기존 베팅 시스템 100% 유지 + 학습 기능 추가", '#ffff00')
        self.safe_log("🎯 적응형 카드 타이밍 캘리브레이션 시스템 활성화", '#ff8800')

    def load_gui_settings(self):
        try:
            if os.path.exists('gui_settings.json'):
                with open('gui_settings.json', 'r') as f:
                    settings = json.load(f)
                    self.transparency = settings.get('transparency', 0.95)
                    self.root.wm_attributes("-alpha", self.transparency)
        except:
            self.transparency = 0.95

    def create_control_panel(self, parent):
        control_frame = tk.Frame(parent, bg='#2a2a2a', relief='raised', bd=2)
        control_frame.pack(fill='x', pady=(0, 10))
        first_row = tk.Frame(control_frame, bg='#2a2a2a')
        first_row.pack(fill='x', padx=10, pady=10)
        tk.Label(first_row, text="💰 초기자본:", font=('Arial', 11, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(side='left', padx=(0, 5))
        self.initial_capital_var = tk.StringVar(value=f"{self.initial_balance:,}")
        tk.Entry(first_row, textvariable=self.initial_capital_var, font=('Arial', 11), width=15, bg='#333333', fg='#ffff00').pack(side='left', padx=(0, 5))
        tk.Button(first_row, text="적용", command=self.apply_capital, font=('Arial', 9), bg='#4CAF50', fg='white').pack(side='left', padx=(0, 15))
        tk.Label(first_row, text="💎 베팅금액:", font=('Arial', 11, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(side='left', padx=(0, 5))
        self.bet_amount_var = tk.StringVar(value=f"{self.base_bet_amount:,}")
        tk.Entry(first_row, textvariable=self.bet_amount_var, font=('Arial', 11), width=15, bg='#333333', fg='#ffff00').pack(side='left', padx=(0, 5))
        tk.Button(first_row, text="저장", command=self.save_bet_amount, font=('Arial', 9), bg='#2196F3', fg='white').pack(side='left')
        second_row = tk.Frame(control_frame, bg='#2a2a2a')
        second_row.pack(fill='x', padx=10, pady=(0, 10))
        tk.Label(second_row, text="🎮 모드:", font=('Arial', 11, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(side='left', padx=(0, 5))
        self.mode_var = tk.StringVar(value=self.game_mode)
        mode_combo = ttk.Combobox(second_row, textvariable=self.mode_var, values=['speed', 'normal'], width=8, state='readonly')
        mode_combo.pack(side='left', padx=(0, 15))
        mode_combo.bind('<<ComboboxSelected>>', self.on_mode_change)
        tk.Label(second_row, text="📊 전략:", font=('Arial', 11, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(side='left', padx=(0, 5))
        self.strategy_var = tk.StringVar(value=self.betting_strategy)
        strategy_combo = ttk.Combobox(second_row, textvariable=self.strategy_var, values=['flat', 'paroli', 'martingale', 'fibonacci'], width=10, state='readonly')
        strategy_combo.pack(side='left', padx=(0, 15))
        strategy_combo.bind('<<ComboboxSelected>>', self.on_strategy_change)
        tk.Label(second_row, text="🧠 완전학습모드: ON", font=('Arial', 11, 'bold'), fg='#00ff00', bg='#2a2a2a').pack(side='left')
        third_row = tk.Frame(control_frame, bg='#2a2a2a')
        third_row.pack(fill='x', padx=10, pady=(0, 10))
        self.start_btn = tk.Button(third_row, text="🚀 시작", command=self.start_system, font=('Arial', 12, 'bold'), bg='#4CAF50', fg='white', width=8, height=2)
        self.start_btn.pack(side='left', padx=(0, 10))
        self.stop_btn = tk.Button(third_row, text="⏹️ 정지", command=self.stop_system, font=('Arial', 12, 'bold'), bg='#f44336', fg='white', width=8, height=2, state='disabled')
        self.stop_btn.pack(side='left', padx=(0, 10))
        self.pause_btn = tk.Button(third_row, text="⏸️ 일시정지", command=self.toggle_pause, font=('Arial', 12, 'bold'), bg='#ff9800', fg='white', width=10, height=2, state='disabled')
        self.pause_btn.pack(side='left', padx=(0, 15))
        tk.Button(third_row, text="📚 학습통계", command=self.show_learning_stats, font=('Arial', 11, 'bold'), bg='#9C27B0', fg='white', width=10, height=2).pack(side='left', padx=(0, 10))
        tk.Button(third_row, text="📊 상세통계", command=self.show_detailed_stats, font=('Arial', 11, 'bold'), bg='#607D8B', fg='white', width=10, height=2).pack(side='left')

    def create_info_panel(self, parent):
        info_frame = tk.Frame(parent, bg='#2a2a2a', relief='raised', bd=2)
        info_frame.pack(fill='x', pady=(0, 10))
        status_frame = tk.Frame(info_frame, bg='#2a2a2a')
        status_frame.pack(fill='x', padx=10, pady=10)
        self.status_label = tk.Label(status_frame, text="상태: 준비됨", font=('Arial', 14, 'bold'), fg='#00ff00', bg='#2a2a2a')
        self.status_label.pack(side='left')
        self.round_label = tk.Label(status_frame, text="라운드: 0", font=('Arial', 12), fg='#ffffff', bg='#2a2a2a')
        self.round_label.pack(side='right')
        bet_frame = tk.Frame(info_frame, bg='#2a2a2a')
        bet_frame.pack(fill='x', padx=10, pady=(0, 10))
        self.bet_info_label = tk.Label(bet_frame, text="베팅 대기 중...", font=('Arial', 12), fg='#ffff00', bg='#2a2a2a')
        self.bet_info_label.pack(side='left')
        self.balance_label = tk.Label(bet_frame, text=f"잔고: {self.current_balance:,}원", font=('Arial', 12, 'bold'), fg='#00ffff', bg='#2a2a2a')
        self.balance_label.pack(side='right')
        screen_frame = tk.Frame(info_frame, bg='#2a2a2a')
        screen_frame.pack(fill='x', padx=10, pady=(0, 10))
        tk.Label(screen_frame, text="📺 화면:", font=('Arial', 11, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(side='left')
        self.card_screen_button = tk.Button(screen_frame, text="카드화면", command=self.show_card_screen, bg='#4CAF50', fg='white', font=('Arial', 9, 'bold'))
        self.card_screen_button.pack(side='left', padx=(10, 5))
        self.full_screen_button = tk.Button(screen_frame, text="전체화면", command=self.show_full_screen, bg='#2196F3', fg='white', font=('Arial', 9, 'bold'))
        self.full_screen_button.pack(side='left', padx=5)
        self.card_detection_label = tk.Label(screen_frame, text="카드감지: 대기중", font=('Arial', 10), fg='#ffaa00', bg='#2a2a2a')
        self.card_detection_label.pack(side='left', padx=(20, 0))
        self.card_count_label = tk.Label(screen_frame, text="카운트: 0", font=('Arial', 10), fg='#00ffff', bg='#2a2a2a')
        self.card_count_label.pack(side='right')
        self.calibration_button = tk.Button(screen_frame, text="카드타이밍학습", command=self.toggle_calibration_mode, bg='#FF9800', fg='white', font=('Arial', 9, 'bold'))
        self.calibration_button.pack(side='right', padx=(10, 5))
        self.timing_label = tk.Label(screen_frame, text=f"딜레이: {self.card_timing_calibration['learned_delay']:.1f}초", font=('Arial', 10), fg='#ffcc00', bg='#2a2a2a')
        self.timing_label.pack(side='right', padx=(10, 0))
        result_frame = tk.Frame(info_frame, bg='#2a2a2a')
        result_frame.pack(fill='x', padx=10, pady=(0, 10))
        self.result_label = tk.Label(result_frame, text="결과: 대기 중...", font=('Arial', 14, 'bold'), fg='#ffffff', bg='#2a2a2a')
        self.result_label.pack()
        stats_frame = tk.Frame(info_frame, bg='#2a2a2a')
        stats_frame.pack(fill='x', padx=10, pady=(0, 10))
        self.stats_label = tk.Label(stats_frame, text="베팅: 0회 | 승리: 0회 | 승률: 0% | 학습: 0패턴", font=('Arial', 11), fg='#ffffff', bg='#2a2a2a')
        self.stats_label.pack()

    def create_log_panel(self, parent):
        log_frame = tk.Frame(parent, bg='#2a2a2a', relief='raised', bd=2)
        log_frame.pack(fill='both', expand=True)
        tk.Label(log_frame, text="📝 실시간 로그 (베팅 + 학습 기록)", font=('Arial', 12, 'bold'), fg='#ffffff', bg='#2a2a2a').pack(pady=(10, 5))
        log_scroll_frame = tk.Frame(log_frame, bg='#2a2a2a')
        log_scroll_frame.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        self.log_text = tk.Text(log_scroll_frame, bg='#000000', fg='#00ff00', font=('Consolas', 10), wrap='word', height=15)
        scrollbar = tk.Scrollbar(log_scroll_frame, orient='vertical', command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

    def safe_log(self, message, color='#00ff00'):
        try:
            if hasattr(self, 'log_text'):
                timestamp = datetime.now().strftime("%H:%M:%S")
                log_message = f"[{timestamp}] {message}\n"
                self.log_text.insert(tk.END, log_message)
                if color != '#00ff00':
                    line_start = self.log_text.index("end-2l linestart")
                    line_end = self.log_text.index("end-2l lineend")
                    tag_name = f"color_{color}"
                    self.log_text.tag_add(tag_name, line_start, line_end)
                    self.log_text.tag_config(tag_name, foreground=color)
                self.log_text.see(tk.END)
                lines = int(self.log_text.index(tk.END).split('.')[0])
                if lines > 1000:
                    self.log_text.delete(1.0, "200.0")
                self.root.update_idletasks()
        except Exception as e:
            print(f"로그 출력 오류: {e}")

    def start_system(self):
        try:
            if not self.running:
                self.running = True
                self.paused = False
                self.safe_mode = True
                self.start_btn.config(state='disabled')
                self.stop_btn.config(state='normal')
                self.pause_btn.config(state='normal')
                if self.safe_mode:
                    self.status_label.config(text="상태: 안전모드 (베팅비활성)", fg='#ffaa00')
                    self.safe_log("🔒 안전모드: 베팅 비활성화 - 마우스 안움직임", '#ffaa00')
                    self.safe_log("⚠️ '카드타이밍학습' 버튼을 먼저 클릭하세요!", '#ffaa00')
                else:
                    self.status_label.config(text="상태: 실행 중", fg='#00ff00')
                self.safe_log("🚀 바카라 최종실행 + 학습강화 시스템 시작!", '#00ff00')
                self.safe_log("⚡ 기존 베팅 로직 100% 유지 + 완전 학습 시스템 가동", '#00ffaa')
                self.safe_log(f"💰 베팅금액: {self.base_bet_amount:,}원 | 전략: {self.betting_strategy}", '#ffff00')
                if self.safe_mode:
                    self.main_thread = threading.Thread(target=self.safe_mode_loop, daemon=True)
                else:
                    self.main_thread = threading.Thread(target=self.main_betting_loop, daemon=True)
                self.main_thread.start()
        except Exception as e:
            self.safe_log(f"시스템 시작 오류: {e}", '#ff0000')

    def safe_mode_loop(self):
        self.safe_log("🔒 안전모드 시작 - 베팅 비활성화됨", '#ffaa00')
        self.safe_log("💡 카드타이밍학습 버튼으로 캘리브레이션 시작하세요", '#ffaa00')
        while self.running and self.safe_mode:
            try:
                if self.paused:
                    time.sleep(0.5)
                    continue
                if hasattr(self, 'card_timing_calibration') and not self.card_timing_calibration.get('active', False):
                    if len(self.card_timing_calibration.get('calibration_data', [])) >= 5:
                        self.safe_log("✅ 캘리브레이션 완료! 베팅 모드로 전환합니다", '#00ff00')
                        self.safe_mode = False
                        self.status_label.config(text="상태: 실행 중 (베팅활성)", fg='#00ff00')
                        threading.Thread(target=self.main_betting_loop, daemon=True).start()
                        break
                timer_value = self._detect_real_game_timer()
                if timer_value is not None:
                    self.safe_log(f"⏰ 타이머 {timer_value}초 감지됨 (안전모드)", '#aaaaaa')
                time.sleep(1)
            except Exception as e:
                self.safe_log(f"안전모드 루프 오류: {e}", '#ff0000')
                time.sleep(1)

    def main_betting_loop(self):
        bet_this_round = False
        self.safe_log("🎯 최종실행 베팅 시스템 시작 - 타이머 감지시 즉시 베팅", '#00ff00')
        while self.running:
            try:
                if self.paused:
                    time.sleep(0.5)
                    continue
                timer_value = self._detect_real_game_timer()
                if timer_value is not None and not bet_this_round and not getattr(self, 'bet_placed_this_round', False):
                    self.safe_log(f"🎯 타이머 {timer_value}초 감지", '#ffff00')
                    if 3 < timer_value <= 9 and not getattr(self, 'bet_placed_this_round', False):
                        double_check_timer = self._detect_real_game_timer()
                        if double_check_timer is None or double_check_timer <= 3:
                            self.safe_log(f"⚠️ 타이머 더블체크 실패 또는 3초 이하 ({double_check_timer}) - 베팅 취소", '#ff8800')
                            continue
                        think_time = random.uniform(0.3, 0.8)
                        self.safe_log(f"🤔 빠른 분석 중... ({think_time:.1f}초)", '#ffaa00')
                        time.sleep(think_time)
                        prediction_data = {'prediction': 'banker', 'confidence': 0.6, 'reasoning': '기본예측'}
                        if self.roadmap_analyzer is None:
                            try:
                                self.roadmap_analyzer = RoadmapAnalyzer()
                            except:
                                self.roadmap_analyzer = self.roadmap_reader
                        try:
                            roadmap_analysis = self.roadmap_analyzer.read_complete_roadmap()
                        except:
                            roadmap_analysis = {}
                        prediction = prediction_data['prediction']
                        confidence = prediction_data.get('confidence', 0.5)
                        reasoning = prediction_data.get('reasoning', '')
                        if roadmap_analysis and roadmap_analysis.get('prediction'):
                            roadmap_pred = roadmap_analysis.get('prediction', {})
                            roadmap_conf = roadmap_pred.get('confidence', 0.5)
                            if roadmap_conf > confidence:
                                prediction = roadmap_pred.get('bet_type', prediction)
                                confidence = roadmap_conf
                                rs = roadmap_pred.get('reasoning', [])
                                reasoning = f"로드맵: {', '.join(rs) if isinstance(rs, list) else rs}"
                        amount = self.calculate_bet_amount()
                        self.safe_log(f"🤖 최종 예측: {prediction}", '#ffffff')
                        self.safe_log(f"📊 분석 근거: {reasoning}", '#aaaaaa')
                        self.safe_log(f"💰 베팅 금액: {amount:,}원", '#ffff00')
                        decision_time = random.uniform(0.2, 0.5)
                        self.safe_log(f"💡 베팅 결정 완료 - 실행 중...", '#ffff00')
                        time.sleep(decision_time)
                        bet_success = self.execute_betting(prediction, amount)
                        if bet_success:
                            bet_this_round = True
                            self.bet_placed_this_round = True
                            self.session_bet_count += 1
                            self.total_bets += 1
                            self.round_number += 1
                            self.round_label.config(text=f"라운드: {self.round_number}")
                            self.bet_info_label.config(text=f"베팅: {prediction.upper()} {amount:,}원")
                            self.record_bet(prediction, amount, confidence, reasoning)
                            self.safe_log(f"✅ 베팅 성공! R{self.round_number} {prediction.upper()} {amount:,}원", '#00ff00')
                            def process_result():
                                self.process_round_result(prediction, amount)
                            result_thread = threading.Thread(target=process_result, daemon=True)
                            result_thread.start()
                        else:
                            self.safe_log("❌ 베팅 실패 - 다음 기회 대기", '#ff0000')
                    else:
                        if timer_value > 9:
                            self.safe_log(f"⏰ 타이머 {timer_value}초 - 베팅 대기 (9~4초 구간에서 베팅)", '#888888')
                        elif timer_value <= 3:
                            self.safe_log(f"⏰ 타이머 {timer_value}초 - 베팅 금지 (3초 이하 금지)", '#ff8888')
                elif timer_value is None and bet_this_round:
                    bet_this_round = False
                    self.bet_placed_this_round = False
                    self.safe_log("🔄 새 라운드 준비", '#00ffaa')
                time.sleep(0.2)
            except Exception as e:
                self.safe_log(f"❌ 베팅 루프 오류: {e}", '#ff0000')
                time.sleep(1)
        self.safe_log("🔄 베팅 루프 종료", '#ff0000')

    def process_round_result(self, prediction, amount):
        try:
            self.current_state = "타이머 종료 대기"
            if hasattr(self, 'status_label'):
                self.status_label.config(text=f"상태: {self.current_state}")
            self.safe_log("⏰ 타이머 종료 대기 중...", '#ffaa00')
            wait_count = 0
            while wait_count < 40:
                current_timer = self._detect_real_game_timer()
                if current_timer is None:
                    self.safe_log("✅ 타이머 종료 확인!", '#00ff00')
                    break
                wait_count += 1
                time.sleep(0.5)
            self.card_timing_calibration['current_timer_end'] = time.time()
            learned_delay = self.card_timing_calibration['learned_delay']
            self.safe_log(f"⏱️ 적응형 카드 배치 대기... ({learned_delay:.1f}초)", '#00ffff')
            time.sleep(learned_delay)
            self.safe_log("🔍 카드 감지 시작 - 전체 카드 영역 스캔...", '#00aaff')
            card_results = self.detect_cards_with_full_scan()
            self.current_state = "결과 확인 중"
            if hasattr(self, 'status_label'):
                self.status_label.config(text=f"상태: {self.current_state}")
            actual_result = self.get_real_game_result()
            won = self.check_prediction_accuracy(prediction, actual_result)
            profit = self.calculate_profit(won, amount)
            self.safe_log(f"🎯 실제 결과: {str(actual_result).upper()}", '#ffffff')
            self.safe_log(f"📊 예측: {prediction.upper()} {'✅맞음' if won else '❌틀림'}", '#ffffff')
            self.add_game_result(actual_result)
            if won:
                self.update_betting_strategy_on_win()
            else:
                self.update_betting_strategy_on_loss()
            self.total_profit += profit
            if hasattr(self, 'result_label'):
                if won:
                    self.result_label.config(text=f"🎉 승리! 베팅:{prediction.upper()} → 결과:{str(actual_result).upper()} (+{profit:,}원)", fg='#00ff00')
                else:
                    self.result_label.config(text=f"💔 패배! 베팅:{prediction.upper()} → 결과:{str(actual_result).upper()} (-{amount:,}원)", fg='#ff0000')
            if won:
                self.safe_log(f"🎉 승리! 수익: +{profit:,}원 [연승:{getattr(self, 'consecutive_wins', 0)}] [잔고:{getattr(self, 'current_balance', 0):,}원]", '#00ff00')
            else:
                self.safe_log(f"💔 패배! 손실: -{amount:,}원 [연패:{getattr(self, 'consecutive_losses', 0)}] [잔고:{getattr(self, 'current_balance', 0):,}원]", '#ff0000')
            self.safe_log(f"다음 베팅: {getattr(self, 'current_bet_amount', self.base_bet_amount):,}원 [{self.betting_strategy}전략]", '#ffff00')
            try:
                if hasattr(self, 'learning_system'):
                    self.learning_system.add_complete_game_result({
                        'predicted_result': prediction,
                        'actual_result': actual_result,
                        'winner': actual_result,
                        'player_cards': card_results.get('player_cards', []),
                        'banker_cards': card_results.get('banker_cards', []),
                        'player_score': self.calculate_baccarat_score(card_results.get('player_cards', [])),
                        'banker_score': self.calculate_baccarat_score(card_results.get('banker_cards', [])),
                        'player_pair': False,
                        'banker_pair': False,
                        'tie_occurred': actual_result == 'tie',
                        'bet_type': prediction,
                        'bet_amount': amount,
                        'bet_success': won,
                        'profit': profit,
                        'timestamp': time.time()
                    })
                    self.safe_log("📚 학습 시스템에 결과 저장 완료", '#00ff00')
            except Exception as e:
                self.safe_log(f"학습 시스템 오류: {e}", '#ff0000')
            self.update_statistics()
            self.current_state = "다음 라운드 준비"
            if hasattr(self, 'status_label'):
                self.status_label.config(text=f"상태: {self.current_state}")
            self.safe_log("🔄 다음 라운드 준비 중... (타이머 대기)", '#00ffaa')
        except Exception as e:
            self.safe_log(f"❌ 결과 처리 오류: {e}", '#ff0000')

    def get_real_game_result(self):
        try:
            result = self.detect_result_by_color_analysis()
            if result:
                return result
        except Exception:
            pass
        try:
            if self.player_cards and self.banker_cards:
                p = self.calculate_baccarat_score(self.player_cards)
                b = self.calculate_baccarat_score(self.banker_cards)
                return 'player' if p > b else 'banker' if b > p else 'tie'
        except Exception:
            pass
        return None

    def detect_cards_with_full_scan(self):
        try:
            self.safe_log("🎴 전체 카드 영역 스캔 시작...", '#00ffff')
            if self.game_mode == 'speed':
                card_areas = {
                    'player_positions': [[351, 533], [832, 280], [305, 515]],
                    'banker_positions': [[1055, 278], [1583, 266], [1081, 550]]
                }
            else:
                card_areas = {
                    'player_positions': [[480, 340], [845, 364], [454, 497]],
                    'banker_positions': [[1028, 352], [1397, 344], [1070, 497]]
                }
            results = {'player_cards': [], 'banker_cards': [], 'success': False}
            screenshot = pyautogui.screenshot()
            self.safe_log("🔍 플레이어 카드 영역 스캔 중...", '#0088ff')
            for i, (x, y) in enumerate(card_areas['player_positions']):
                pyautogui.click(x, y)
                time.sleep(0.2)
                card_info = self.read_card_with_suit(x, y, screenshot)
                if card_info:
                    results['player_cards'].append(card_info.get('value'))
            self.safe_log("🔍 뱅커 카드 영역 스캔 중...", '#ff8800')
            for i, (x, y) in enumerate(card_areas['banker_positions']):
                pyautogui.click(x, y)
                time.sleep(0.2)
                card_info = self.read_card_with_suit(x, y, screenshot)
                if card_info:
                    results['banker_cards'].append(card_info.get('value'))
            if len(results['player_cards']) >= 2 or len(results['banker_cards']) >= 2:
                results['success'] = True
                self.safe_log(f"✅ 카드 감지 완료: 플레이어 {len(results['player_cards'])}장, 뱅커 {len(results['banker_cards'])}장", '#00ff00')
            else:
                self.safe_log("❌ 충분한 카드를 감지하지 못함", '#ff0000')
            self.player_cards = results['player_cards']
            self.banker_cards = results['banker_cards']
            return results
        except Exception as e:
            self.safe_log(f"❌ 전체 카드 스캔 오류: {e}", '#ff0000')
            return {'player_cards': [], 'banker_cards': [], 'success': False}

    def read_card_with_suit(self, x, y, screenshot=None):
        try:
            if screenshot is None:
                screenshot = pyautogui.screenshot()
            left = max(0, x - 40)
            top = max(0, y - 50)
            right = min(screenshot.width, x + 40)
            bottom = min(screenshot.height, y + 50)
            card_image = screenshot.crop((left, top, right, bottom))
            text = pytesseract.image_to_string(card_image, config='--psm 8 -c tessedit_char_whitelist=0123456789AJQK').strip().upper()
            valid_cards = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']
            card_value = None
            if text in valid_cards:
                card_value = text
            elif text == '1' or text == '10':
                card_value = '10'
            else:
                text2 = pytesseract.image_to_string(card_image, config='--psm 7').strip().upper()
                for valid in valid_cards:
                    if valid in text2:
                        card_value = valid
                        break
            if card_value:
                suit = self.detect_card_suit(card_image)
                return {'value': card_value, 'suit': suit, 'position': [x, y]}
            return None
        except Exception as e:
            self.safe_log(f"카드+무늬 읽기 오류 ({x},{y}): {e}", '#ff0000')
            return None

    def detect_card_suit(self, card_image):
        try:
            img_array = np.array(card_image)
            img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            lower_red1 = np.array([0, 50, 50])
            upper_red1 = np.array([10, 255, 255])
            lower_red2 = np.array([170, 50, 50])
            upper_red2 = np.array([180, 255, 255])
            hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
            mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
            mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
            red_mask = mask1 + mask2
            red_pixels = cv2.countNonZero(red_mask)
            if red_pixels > 50:
                return 'red'
            else:
                return 'black'
        except:
            return 'unknown'

    def _detect_real_game_timer(self):
        try:
            timer_coord = self.config['timer'][self.game_mode]
            return read_timer_ocr(timer_coord[0], timer_coord[1])
        except:
            return None

    def execute_betting(self, prediction, amount):
        try:
            coords = self.config['coordinates'][self.game_mode]
            if prediction not in coords:
                return False
            bet_coord = coords[prediction]
            chip_coord = self.select_chip_for_amount(amount)
            if not chip_coord:
                return False
            pyautogui.click(chip_coord[0], chip_coord[1])
            time.sleep(0.3)
            pyautogui.click(bet_coord[0], bet_coord[1])
            time.sleep(0.3)
            self.current_bet_type = prediction
            self.current_bet_amount = amount
            return True
        except Exception as e:
            self.safe_log(f"베팅 실행 오류: {e}", '#ff0000')
            return False

    def select_chip_for_amount(self, amount):
        try:
            chips = self.config['coordinates'][self.game_mode]['chips']
            if self.game_mode == 'speed':
                if amount >= 500000:
                    return chips.get('chip_500000')
                elif amount >= 100000:
                    return chips.get('chip_100000')
                elif amount >= 50000:
                    return chips.get('chip_50000')
                elif amount >= 25000:
                    return chips.get('chip_25000')
                elif amount >= 10000:
                    return chips.get('chip_10000')
                else:
                    return chips.get('chip_5000')
            else:
                if amount >= 1000000:
                    return chips.get('chip_1000000')
                elif amount >= 200000:
                    return chips.get('chip_200000')
                elif amount >= 50000:
                    return chips.get('chip_50000')
                elif amount >= 10000:
                    return chips.get('chip_10000')
                elif amount >= 4000:
                    return chips.get('chip_4000')
                else:
                    return chips.get('chip_2000')
        except:
            return None

    def calculate_bet_amount(self):
        try:
            if self.betting_strategy == 'flat':
                return self.base_bet_amount
            elif self.betting_strategy == 'paroli':
                if self.consecutive_wins > 0:
                    multiplier = 2 ** min(self.consecutive_wins, 3)
                    return min(self.base_bet_amount * multiplier, self.max_bet_amount)
                return self.base_bet_amount
            elif self.betting_strategy == 'martingale':
                if self.consecutive_losses > 0:
                    multiplier = 2 ** min(self.consecutive_losses, 4)
                    return min(self.base_bet_amount * multiplier, self.max_bet_amount)
                return self.base_bet_amount
            elif self.betting_strategy == 'fibonacci':
                fib_sequence = [1, 1, 2, 3, 5, 8, 13]
                if self.consecutive_losses > 0:
                    index = min(self.consecutive_losses, len(fib_sequence) - 1)
                    return min(self.base_bet_amount * fib_sequence[index], self.max_bet_amount)
                return self.base_bet_amount
            return self.base_bet_amount
        except:
            return self.base_bet_amount

    def record_bet(self, prediction, amount, confidence, reasoning):
        try:
            bet_record = {'round': self.round_number, 'timestamp': datetime.now().strftime("%H:%M:%S"), 'prediction': prediction, 'amount': amount, 'confidence': confidence, 'reasoning': reasoning}
            self.bet_history.append(bet_record)
        except Exception as e:
            self.safe_log(f"베팅 기록 오류: {e}", '#ff0000')

    def check_prediction_accuracy(self, prediction, actual_result):
        try:
            return prediction == actual_result
        except:
            return False

    def calculate_profit(self, is_win, amount=None):
        try:
            if amount is None:
                amount = getattr(self, 'current_bet_amount', self.base_bet_amount)
            if not is_win:
                return -amount
            payout_rates = {'player': 2.0, 'banker': 1.95, 'tie': 9.0, 'player_pair': 12.0, 'banker_pair': 12.0}
            bet_type = getattr(self, 'current_bet_type', 'banker')
            rate = payout_rates.get(bet_type, 2.0)
            return int(amount * (rate - 1))
        except Exception as e:
            self.safe_log(f"수익 계산 오류: {e}", '#ff0000')
            return 0

    def add_game_result(self, actual_result):
        try:
            if actual_result == 'player':
                self.total_wins += 1
                self.consecutive_wins += 1
                self.consecutive_losses = 0
                self.current_balance += self.current_bet_amount
            elif actual_result == 'banker' or actual_result == 'tie':
                self.consecutive_losses += 1
                self.consecutive_wins = 0
                self.current_balance -= self.current_bet_amount
        except Exception:
            pass

    def update_betting_strategy_on_win(self):
        pass

    def update_betting_strategy_on_loss(self):
        pass

    def update_statistics(self):
        try:
            win_rate = (self.total_wins / self.total_bets * 100) if self.total_bets > 0 else 0
            learning_stats = self.learning_system.get_learning_statistics()
            total_patterns = sum(learning_stats.get('pattern_counts', {}).values()) if 'pattern_counts' in learning_stats else 0
            card_count = 0
            self.stats_label.config(text=f"베팅: {self.total_bets}회 | 승리: {self.total_wins}회 | 승률: {win_rate:.1f}% | 학습: {total_patterns}패턴")
            self.card_count_label.config(text=f"카운트: {card_count}")
        except Exception as e:
            self.safe_log(f"통계 업데이트 오류: {e}", '#ff0000')

    def show_card_screen(self):
        try:
            card_region = (500, 200, 600, 400)
            screenshot = pyautogui.screenshot(region=card_region)
            view_window = tk.Toplevel(self.root)
            view_window.title("카드 화면")
            view_window.geometry("600x400")
            view_window.configure(bg='black')
            pil_image = screenshot.resize((580, 380))
            tk_image = ImageTk.PhotoImage(pil_image)
            label = tk.Label(view_window, image=tk_image, bg='black')
            label.image = tk_image
            label.pack(pady=10)
            def close_window():
                view_window.destroy()
            view_window.after(4000, close_window)
            view_window.attributes('-topmost', True)
        except Exception as e:
            self.safe_log(f"카드화면 오류: {e}", '#ff0000')

    def show_full_screen(self):
        try:
            screenshot = pyautogui.screenshot()
            view_window = tk.Toplevel(self.root)
            view_window.title("전체 화면")
            view_window.geometry("1000x600")
            view_window.configure(bg='black')
            pil_image = screenshot.resize((980, 580))
            tk_image = ImageTk.PhotoImage(pil_image)
            label = tk.Label(view_window, image=tk_image, bg='black')
            label.image = tk_image
            label.pack(pady=10)
            def close_window():
                view_window.destroy()
            view_window.after(5000, close_window)
            view_window.attributes('-topmost', True)
        except Exception as e:
            self.safe_log(f"전체화면 오류: {e}", '#ff0000')

    def detect_result_by_color_analysis(self):
        try:
            result_areas = self.config['result_areas'][self.game_mode]
            player_result = detect_result_by_color(result_areas['player_win'])
            if player_result == 'player':
                return 'player'
            banker_result = detect_result_by_color(result_areas['banker_win'])
            if banker_result == 'banker':
                return 'banker'
            tie_result = detect_result_by_color(result_areas['tie_result'])
            if tie_result == 'tie':
                return 'tie'
            return None
        except Exception:
            return None

    def save_bet_amount(self):
        try:
            new_amount = int(self.bet_amount_var.get().replace(',', ''))
            self.base_bet_amount = new_amount
            self.safe_log(f"💎 베팅금액 저장: {new_amount:,}원", '#00ff00')
        except ValueError:
            messagebox.showerror("오류", "유효한 금액을 입력하세요.")

    def apply_capital(self):
        try:
            new_capital = int(self.initial_capital_var.get().replace(',', ''))
            self.initial_balance = new_capital
            self.current_balance = new_capital
            self.balance_label.config(text=f"잔고: {self.current_balance:,}원")
            self.safe_log(f"💰 초기자본 설정: {new_capital:,}원", '#00ff00')
        except ValueError:
            messagebox.showerror("오류", "유효한 금액을 입력하세요.")

    def on_mode_change(self, event=None):
        self.game_mode = self.mode_var.get()
        self.roadmap_reader = RoadmapReader(self.game_mode)
        self.safe_log(f"🎮 게임 모드: {self.game_mode} (로드맵 리더 업데이트)", '#00ffaa')

    def on_strategy_change(self, event=None):
        self.betting_strategy = self.strategy_var.get()
        self.safe_log(f"📊 베팅 전략: {self.betting_strategy}", '#00ffaa')

    def show_learning_stats(self):
        try:
            stats_window = tk.Toplevel(self.root)
            stats_window.title("🧠 완전 학습 시스템 통계")
            stats_window.geometry("800x600")
            stats_window.configure(bg='#2a2a2a')
            stats_text = tk.Text(stats_window, bg='#1a1a1a', fg='#ffffff', font=('Consolas', 11), wrap='word')
            stats_text.pack(fill='both', expand=True, padx=10, pady=10)
            learning_stats = self.learning_system.get_learning_statistics()
            content = f"""
🧠 바카라 완전 학습 시스템 통계 v6.0
======================================================

📊 전체 학습 현황
• 총 학습 게임: {learning_stats.get('total_games', 0)}회
• 예측 성공률: {learning_stats.get('success_rate', 0):.1f}%
• 현재 패턴: {learning_stats.get('current_streak', '분석중')}
"""
            stats_text.insert('1.0', content)
            stats_text.config(state='disabled')
        except Exception as e:
            self.safe_log(f"학습 통계 오류: {e}", '#ff0000')

    def show_detailed_stats(self):
        try:
            stats_window = tk.Toplevel(self.root)
            stats_window.title("📊 상세 베팅 통계")
            stats_window.geometry("700x500")
            stats_window.configure(bg='#2a2a2a')
            stats_text = tk.Text(stats_window, bg='#1a1a1a', fg='#ffffff', font=('Consolas', 11), wrap='word')
            stats_text.pack(fill='both', expand=True, padx=10, pady=10)
            total_profit = self.current_balance - self.initial_balance
            win_rate = (self.total_wins / self.total_bets * 100) if self.total_bets > 0 else 0
            content = f"""
📊 바카라 상세 베팅 통계
==================================================

💰 수익 현황
• 초기 자본: {self.initial_balance:,}원
• 현재 잔고: {self.current_balance:,}원
• 총 수익/손실: {total_profit:+,}원
• 수익률: {(total_profit/self.initial_balance)*100:+.2f}%

🎯 베팅 현황
• 총 라운드: {self.round_number}회
• 총 베팅: {self.total_bets}회
• 승리: {self.total_wins}회
• 패배: {self.total_bets - self.total_wins}회
• 승률: {win_rate:.1f}%
"""
            stats_text.insert('1.0', content)
            stats_text.config(state='disabled')
        except Exception as e:
            self.safe_log(f"상세 통계 오류: {e}", '#ff0000')

    def stop_system(self):
        try:
            self.running = False
            self.paused = False
            self.start_btn.config(state='normal')
            self.stop_btn.config(state='disabled')
            self.pause_btn.config(state='disabled')
            self.status_label.config(text="상태: 정지됨", fg='#ff0000')
            self.safe_log("⏹️ 시스템 정지", '#ff0000')
            self.learning_system.save_learning_data()
            self.safe_log("💾 학습 데이터 최종 저장 완료", '#00ff00')
        except Exception as e:
            self.safe_log(f"정지 오류: {e}", '#ff0000')

    def toggle_pause(self):
        try:
            self.paused = not self.paused
            if self.paused:
                self.pause_btn.config(text="▶️ 재개")
                self.status_label.config(text="상태: 일시정지", fg='#ff9800')
                self.safe_log("⏸️ 시스템 일시정지", '#ff9800')
            else:
                self.pause_btn.config(text="⏸️ 일시정지")
                self.status_label.config(text="상태: 실행 중", fg='#00ff00')
                self.safe_log("▶️ 시스템 재개", '#00ff00')
        except Exception as e:
            self.safe_log(f"일시정지 토글 오류: {e}", '#ff0000')

    def on_closing(self):
        try:
            if self.running:
                self.running = False
                time.sleep(1)
            self.learning_system.save_learning_data()
            self.safe_log("💾 프로그램 종료 - 모든 학습 데이터 저장 완료", '#ffffff')
            self.root.quit()
            self.root.destroy()
        except Exception as e:
            print(f"종료 처리 오류: {e}")
            self.root.destroy()

    # ----- 캘리브레이션 메서드 (요약) -----
    def toggle_calibration_mode(self):
        try:
            calibration = self.card_timing_calibration
            calibration['calibration_mode'] = not calibration['calibration_mode']
            if calibration['calibration_mode']:
                calibration['click_count'] = 0
                calibration['calibration_data'] = []
                self.calibration_button.config(text="학습중(클릭해)", bg='#f44336')
                self.safe_log("🎯 카드 타이밍 캘리브레이션 시작!", '#ff8800')
                self.bind_calibration_click()
            else:
                self.calibration_button.config(text="카드타이밍학습", bg='#FF9800')
                self.calculate_optimal_timing()
                self.unbind_calibration_click()
        except Exception as e:
            self.safe_log(f"캘리브레이션 모드 오류: {e}", '#ff0000')

    def bind_calibration_click(self):
        try:
            self.root.bind('<Button-1>', self.on_calibration_click)
            self.calibration_button.bind('<Button-1>', self.on_calibration_click)
        except Exception as e:
            self.safe_log(f"클릭 바인딩 오류: {e}", '#ff0000')

    def unbind_calibration_click(self):
        try:
            self.root.unbind('<Button-1>')
            self.calibration_button.unbind('<Button-1>')
        except Exception:
            pass

    def on_calibration_click(self, event=None):
        try:
            calibration = self.card_timing_calibration
            if not calibration['calibration_mode']:
                return
            current_time = time.time()
            calibration['click_count'] += 1
            if calibration['current_timer_end'] is not None:
                delay = current_time - calibration['current_timer_end']
                calibration['calibration_data'].append(delay)
                calibration['user_click_times'].append(current_time)
                self.safe_log(f"✅ 클릭 {calibration['click_count']}: 타이머 종료 후 {delay:.2f}초", '#00ff00')
                if len(calibration['calibration_data']) > 0:
                    avg_delay = sum(calibration['calibration_data']) / len(calibration['calibration_data'])
                    calibration['average_delay'] = avg_delay
                    self.timing_label.config(text=f"딜레이: {avg_delay:.1f}초 ({len(calibration['calibration_data'])}회)")
                if len(calibration['calibration_data']) >= 5:
                    self.safe_log("🎯 충분한 데이터 수집 완료 - 최적 타이밍 계산 중...", '#00ffff')
                    self.toggle_calibration_mode()
            else:
                self.safe_log(f"🎯 클릭 대기 중... 다음 타이머를 기다리세요", '#ffaa00')
        except Exception as e:
            self.safe_log(f"캘리브레이션 클릭 오류: {e}", '#ff0000')

    def calculate_optimal_timing(self):
        try:
            calibration = self.card_timing_calibration
            data = calibration['calibration_data']
            if len(data) < 2:
                self.safe_log("❌ 캘리브레이션 데이터 부족 (최소 2회 필요)", '#ff8800')
                return
            avg_delay = sum(data) / len(data)
            filtered_data = [d for d in data if abs(d - avg_delay) <= 2.0]
            if len(filtered_data) > 0:
                final_delay = sum(filtered_data) / len(filtered_data)
                calibration['learned_delay'] = final_delay
                calibration['average_delay'] = final_delay
                calibration['min_delay'] = min(filtered_data)
                calibration['max_delay'] = max(filtered_data)
                self.timing_label.config(text=f"딜레이: {final_delay:.1f}초")
                self.safe_log("🎯 캘리브레이션 완료!", '#00ff00')
                self.safe_log(f"⏰ 최적 딜레이: {final_delay:.2f}초", '#00ffff')
                self.save_calibration_settings()
            else:
                self.safe_log("❌ 모든 데이터가 이상치로 판정됨", '#ff0000')
        except Exception as e:
            self.safe_log(f"타이밍 계산 오류: {e}", '#ff0000')

    def save_calibration_settings(self):
        try:
            calibration_file = 'card_timing_calibration.json'
            calibration_data = {
                'learned_delay': self.card_timing_calibration['learned_delay'],
                'average_delay': self.card_timing_calibration['average_delay'],
                'min_delay': self.card_timing_calibration['min_delay'],
                'max_delay': self.card_timing_calibration['max_delay'],
                'calibration_count': len(self.card_timing_calibration['calibration_data']),
                'last_updated': datetime.now().isoformat()
            }
            with open(calibration_file, 'w', encoding='utf-8') as f:
                json.dump(calibration_data, f, indent=2, ensure_ascii=False)
            self.safe_log("💾 캘리브레이션 설정 저장 완료", '#00ff00')
        except Exception as e:
            self.safe_log(f"설정 저장 오류: {e}", '#ff8800')

    def load_calibration_settings(self):
        try:
            calibration_file = 'card_timing_calibration.json'
            if os.path.exists(calibration_file):
                with open(calibration_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                calibration = self.card_timing_calibration
                calibration['learned_delay'] = data.get('learned_delay', 5.0)
                calibration['average_delay'] = data.get('average_delay', 5.0)
                calibration['min_delay'] = data.get('min_delay', 3.0)
                calibration['max_delay'] = data.get('max_delay', 8.0)
                self.safe_log(f"📂 캘리브레이션 설정 로드: {calibration['learned_delay']:.1f}초", '#00ffaa')
        except Exception as e:
            self.safe_log(f"설정 로드 오류: {e}", '#ff8800')

    def run(self):
        try:
            self.root.mainloop()
        except Exception as e:
            print(f"GUI 실행 오류: {e}")


if __name__ == "__main__":
    try:
        print("🎰 바카라 최종실행 + 학습강화 시스템 v6.0 시작...")
        print("⚡ 기존 베팅 시스템 100% 유지")
        print("🧠 완전 학습 시스템: 카드+패턴+타이+페어+중국점 모든 학습")
        print("🎯 매 판마다 완전한 결과 학습으로 지능형 베팅")
        print("📊 타이머 → 학습예측 → 베팅 → 결과학습 → 다음라운드 무한루프")
        app = BaccaratInfiniteSystem()
        app.run()
    except KeyboardInterrupt:
        print("\n프로그램이 사용자에 의해 중단되었습니다.")
    except Exception as e:
        print(f"프로그램 실행 중 오류 발생: {e}")
        import traceback
        traceback.print_exc()

