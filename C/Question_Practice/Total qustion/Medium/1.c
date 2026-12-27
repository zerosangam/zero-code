#include <stdio.h>

int main()
{
    int a = 40;
    if (a <= 100 && a >= 90)
    {
        printf(" A++\n");
    }
    else if (a <= 89 && a >= 70)
    {
        printf("B\n");
    }
    else if (a <= 69 && a >= 40)
    {
        printf("C\n");
    }
    else
        printf(" F\n");

    return 0;
}