case "$problem_class" in
    A)
        array_size=2500000
        repfact=1
        ;;
    B)
        array_size=2500000
        repfact=75
        ;;
    C)
        array_size=2500000
        repfact=150
        ;;
    *)
        echo "Unknown problem class: $problem_class"
        exit 1
        ;;
esac