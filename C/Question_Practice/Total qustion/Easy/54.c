#include <stdio.h>
int call(int number)
{
    printf(" This is a %d \n", number);
}

int main()
{
    int a;
    printf("Enter your number : \n");
    if (scanf("%d", &a) != 1)
    {
        printf("only digit \n");
        return 0;
    }
    call(a);

    return 0;
}