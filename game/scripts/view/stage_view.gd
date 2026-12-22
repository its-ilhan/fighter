extends Node2D
## A plain practice stage. Real stages replace this in Step 4.
## The ground line is y = 0 and the stage is centred on x = 0.


func _draw() -> void:
	draw_rect(Rect2(-480, -300, 960, 300), Color("23233a"))
	for i in range(-480, 480, 40):
		draw_line(Vector2(i, -300), Vector2(i, 0), Color("2a2a45"))
	for i in range(-280, 0, 40):
		draw_line(Vector2(-480, i), Vector2(480, i), Color("2a2a45"))
	draw_rect(Rect2(-480, 0, 960, 100), Color("3a3548"))
	draw_rect(Rect2(-480, 0, 960, 3), Color("6d6480"))
	# Marks the middle and the two walls.
	draw_rect(Rect2(-1, 3, 2, 10), Color("6d6480"))
	draw_rect(Rect2(-480, -300, 6, 300), Color("6d6480"))
	draw_rect(Rect2(474, -300, 6, 300), Color("6d6480"))
