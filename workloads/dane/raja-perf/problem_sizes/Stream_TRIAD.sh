case "$problem_class" in
    A) array_size=$((15 * 100000)) ;;
    B) array_size=$((45 * 100000)) ;;
    C) array_size=$((90 * 100000)) ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac